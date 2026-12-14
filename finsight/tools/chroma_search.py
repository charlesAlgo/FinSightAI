"""Semantic passage search using ChromaDB."""

import uuid

import chromadb
from chromadb.config import Settings

from finsight.kb.models import Chunk
from finsight.kb.store import KnowledgeStore
from finsight.models import Passage


class ChromaPassageSearch:
    def __init__(self, store: KnowledgeStore):
        self.store = store
        self.client = chromadb.EphemeralClient(settings=Settings(anonymized_telemetry=False))
        self.collection = None
        self.chunks: dict[str, Chunk] = {}

    def rebuild(self, version_id: str) -> None:
        # Remove the previous index.
        if self.collection is not None:
            self.client.delete_collection(name=self.collection.name)

        self.collection = None

        # Load the existing FCAC chunks.
        chunks = self.store.chunks(version_id)

        self.chunks = {chunk.chunk_id: chunk for chunk in chunks}

        if not chunks:
            return

        # Create a vector collection using cosine distance.
        self.collection = self.client.create_collection(
            name=f"finsight-{uuid.uuid4().hex}", configuration={"hnsw": {"space": "cosine"}}
        )

        # Index the original documents.
        self.collection.add(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            metadatas=[
                {
                    "version_id": chunk.version_id,
                    "heading": chunk.heading,
                    "position": chunk.position,
                }
                for chunk in chunks
            ],
        )

    def search_passages(self, query: str, k: int = 3) -> list[Passage]:

        if self.collection is None or not query.strip() or k <= 0 or not self.chunks:
            return []

        results = self.collection.query(
            query_texts=[query], n_results=min(k, len(self.chunks)), include=["distances"]
        )

        passages = []

        for chunk_id, distance in zip(results["ids"][0], results["distances"][0], strict=True):
            chunk = self.chunks[chunk_id]

            # Convert cosine distance into similarity.
            score = round(min(1.0, 1.0 - float(distance)), 6)

            if score <= 0:
                continue

            passages.append(
                Passage(
                    chunk_id=chunk.chunk_id,
                    version_id=chunk.version_id,
                    heading_path=chunk.heading,
                    position=chunk.position,
                    text=chunk.text,
                    score=score,
                    facet_id="",
                )
            )

        return sorted(passages, key=lambda p: (-p.score, p.chunk_id))
