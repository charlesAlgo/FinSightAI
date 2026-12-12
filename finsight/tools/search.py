"""TF-IDF passage search over the knowledge base."""

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from finsight.kb.models import Chunk
from finsight.kb.store import KnowledgeStore
from finsight.models import Passage


class PassageSearch:
    def __init__(self, store: KnowledgeStore):
        self.store = store
        self.vectorizer: TfidfVectorizer | None = None
        self.matrix = None
        self.chunks: list[Chunk] = []

    def rebuild(self, version_id: str) -> None:
        self.chunks = self.store.chunks(version_id)
        if not self.chunks:
            self.vectorizer = None
            self.matrix = None
            return
        self.vectorizer = TfidfVectorizer()
        self.matrix = self.vectorizer.fit_transform([c.text for c in self.chunks])

    def search_passages(self, query: str, k: int = 3) -> list[Passage]:
        if self.vectorizer is None or self.matrix is None or not self.chunks:
            return []
        query_vec = self.vectorizer.transform([query])
        scores = cosine_similarity(query_vec, self.matrix).flatten()

        scored = [(scores[i], self.chunks[i]) for i in range(len(self.chunks)) if scores[i] > 0]
        scored.sort(key=lambda pair: (-pair[0], pair[1].chunk_id))

        return [
            Passage(
                chunk_id=chunk.chunk_id,
                version_id=chunk.version_id,
                heading_path=chunk.heading,
                position=chunk.position,
                text=chunk.text,
                score=round(float(score), 6),
                facet_id="",
            )
            for score, chunk in scored[:k]
        ]
