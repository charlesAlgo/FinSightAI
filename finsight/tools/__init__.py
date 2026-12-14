"""Search backends behind the ISearch interface (INTERFACES.md)."""

from typing import Protocol

from finsight.kb.store import KnowledgeStore
from finsight.models import Passage

SEARCH_BACKENDS = ("chroma", "tfidf")


class SearchBackend(Protocol):
    def rebuild(self, version_id: str) -> None: ...

    def search_passages(self, query: str, k: int = 3) -> list[Passage]: ...


def build_search(store: KnowledgeStore, backend: str) -> SearchBackend:
    """Create the search backend named by Settings.search_backend.

    "chroma" (default): embedding search, ADR-010. "tfidf": the baseline, ADR-004.
    The chroma import is lazy, so the TF-IDF path never loads chromadb.
    """
    if backend == "chroma":
        from finsight.tools.chroma_search import ChromaPassageSearch

        return ChromaPassageSearch(store)
    if backend == "tfidf":
        from finsight.tools.search import PassageSearch

        return PassageSearch(store)
    raise ValueError(f"Unknown SEARCH_BACKEND {backend!r}; expected one of {SEARCH_BACKENDS}")
