"""Embedding passage search with ChromaDB (ADR-010).

The embedding model (all-MiniLM-L6-v2, ONNX, run on the CPU) is downloaded once
at setup with ``python -m finsight.tools.chroma_search --download``. During a run
it is only read from disk: if it is missing, search raises EmbeddingModelMissing
instead of downloading it, so a run makes no network call (NFR-06).

Ranking is exact and repeatable (NFR-07): every chunk is scored, scores are
rounded to 6 decimals and ties are broken by chunk ID, as in PassageSearch.
"""

import argparse
import uuid
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from finsight.kb.models import Chunk
from finsight.kb.store import KnowledgeStore
from finsight.models import Passage

DOWNLOAD_COMMAND = "python -m finsight.tools.chroma_search --download"

# The files ONNXMiniLM_L6_V2 needs. If any is missing, chromadb would download them.
MODEL_FILES = (
    "config.json",
    "model.onnx",
    "special_tokens_map.json",
    "tokenizer_config.json",
    "tokenizer.json",
    "vocab.txt",
)

CPU_ONLY = ["CPUExecutionProvider"]


class EmbeddingModelMissing(RuntimeError):
    """The embedding model has not been downloaded during setup."""


def model_dir() -> Path:
    return Path(ONNXMiniLM_L6_V2.DOWNLOAD_PATH) / ONNXMiniLM_L6_V2.EXTRACTED_FOLDER_NAME


def model_is_downloaded() -> bool:
    folder = model_dir()
    return all((folder / name).is_file() for name in MODEL_FILES)


def local_embedding_function() -> ONNXMiniLM_L6_V2:
    """Return the embedding function, loading the model from disk only.

    The check runs before chromadb ever calls the model, so chromadb's own
    download-on-first-use never runs during a FinSight run.
    """
    if not model_is_downloaded():
        raise EmbeddingModelMissing(
            f"The embedding model is not in {model_dir()}. Run `{DOWNLOAD_COMMAND}` once "
            "during setup, or set SEARCH_BACKEND=tfidf. Search never downloads it during "
            "a run (NFR-06)."
        )
    return ONNXMiniLM_L6_V2(preferred_providers=list(CPU_ONLY))


def download_embedding_model() -> Path:
    """Setup step: download and verify the model (chromadb checks its SHA-256)."""
    ONNXMiniLM_L6_V2(preferred_providers=list(CPU_ONLY))(["warm-up"])
    return model_dir()


class ChromaPassageSearch:
    def __init__(self, store: KnowledgeStore, embedding_function=None):
        self.store = store
        self.embedding_function = embedding_function or local_embedding_function()
        self.client = chromadb.EphemeralClient(settings=ChromaSettings(anonymized_telemetry=False))
        self.collection = None
        self.chunks: dict[str, Chunk] = {}

    def rebuild(self, version_id: str) -> None:
        # Remove the previous index.
        if self.collection is not None:
            self.client.delete_collection(name=self.collection.name)

        self.collection = None

        chunks = self.store.chunks(version_id)
        self.chunks = {chunk.chunk_id: chunk for chunk in chunks}

        if not chunks:
            return

        # A unique name, because every EphemeralClient in a process shares one store.
        self.collection = self.client.create_collection(
            name=f"finsight-{uuid.uuid4().hex}",
            embedding_function=self.embedding_function,
            configuration={"hnsw": {"space": "cosine"}},
        )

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

        # Score every chunk, not just HNSW's approximate top k, so the ranking is
        # exact and ties at the cut-off are broken by chunk ID (NFR-07).
        results = self.collection.query(
            query_texts=[query], n_results=len(self.chunks), include=["distances"]
        )

        scored: list[tuple[float, Chunk]] = []
        for chunk_id, distance in zip(results["ids"][0], results["distances"][0], strict=True):
            # Cosine distance is 1 - cosine similarity.
            score = round(min(1.0, 1.0 - float(distance)), 6)
            if score > 0:
                scored.append((score, self.chunks[chunk_id]))

        scored.sort(key=lambda pair: (-pair[0], pair[1].chunk_id))

        return [
            Passage(
                chunk_id=chunk.chunk_id,
                version_id=chunk.version_id,
                heading_path=chunk.heading,
                position=chunk.position,
                text=chunk.text,
                score=score,
                facet_id="",
            )
            for score, chunk in scored[:k]
        ]


def main() -> None:
    parser = argparse.ArgumentParser(description="ChromaDB passage search setup.")
    parser.add_argument(
        "--download",
        action="store_true",
        help="download the embedding model once, during setup (needs internet)",
    )
    args = parser.parse_args()
    if args.download:
        print(f"Embedding model ready in {download_embedding_model()}")
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
