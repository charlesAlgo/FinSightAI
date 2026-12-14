import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pytest
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

from finsight.config import Settings
from finsight.kb.ingest import load_snapshot
from finsight.kb.models import Chunk, SourceVersion
from finsight.kb.store import KnowledgeStore
from finsight.models import Passage
from finsight.tools import build_search, chroma_search
from finsight.tools.chroma_search import ChromaPassageSearch, EmbeddingModelMissing
from finsight.tools.search import PassageSearch

REPO_ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT_DIR = REPO_ROOT / "data" / "snapshot"
TOY_VERSION = "v-toy-001"


class ConstantEmbedding(EmbeddingFunction[Documents]):
    """Gives every text the same vector, so every chunk ties on score."""

    def __init__(self) -> None:
        pass

    def __call__(self, input: Documents) -> Embeddings:
        return [np.array([1.0, 0.0, 0.0], dtype=np.float32) for _ in input]

    @staticmethod
    def name() -> str:
        return "finsight-constant-test"

    def get_config(self) -> dict:
        return {}

    @staticmethod
    def build_from_config(config: dict) -> "ConstantEmbedding":
        return ConstantEmbedding()


def _toy_store(tmp_path: Path, texts: list[str]) -> KnowledgeStore:
    store = KnowledgeStore(tmp_path / "toy.sqlite")
    store.initialize()
    version = SourceVersion(
        version_id=TOY_VERSION,
        url="https://example.com",
        title="Toy",
        fetched_at=datetime(2024, 1, 1),
        content_hash="toy",
        active=True,
    )
    chunks = [
        Chunk(
            chunk_id=f"{TOY_VERSION}-{i:04d}",
            version_id=TOY_VERSION,
            heading="Toy heading",
            position=i,
            text=text,
        )
        for i, text in enumerate(texts)
    ]
    store.save_snapshot(version, chunks)
    return store


@pytest.fixture(scope="module")
def snapshot_store(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("kb") / "test.sqlite"
    load_snapshot(SNAPSHOT_DIR, db_path)
    return KnowledgeStore(db_path)


@pytest.fixture(scope="module")
def search(embedding_model, snapshot_store):
    engine = ChromaPassageSearch(snapshot_store)
    engine.rebuild(snapshot_store.active_version().version_id)
    return engine


# --- Search behaviour on the real snapshot (needs the embedding model) ---


def test_index_created(search):
    assert search.collection is not None
    assert len(search.chunks) > 0
    assert search.collection.count() == len(search.chunks)


def test_relevant_passage(search):
    results = search.search_passages("What happens if I exceed my transaction limit?", k=3)

    assert results
    assert any("monthly transaction limit" in p.text.lower() for p in results)


def test_result_type(search):
    results = search.search_passages("banking fees")

    assert results
    assert all(isinstance(p, Passage) for p in results)


def test_k_limit(search):
    results = search.search_passages("chequing accounts", k=2)

    assert 0 < len(results) <= 2


def test_positive_scores(search):
    results = search.search_passages("monthly fees")

    assert results
    assert all(0 < p.score <= 1 for p in results)


def test_ranking(search):
    results = search.search_passages("transaction fees")

    scores = [p.score for p in results]

    assert scores == sorted(scores, reverse=True)


def test_original_metadata(search):
    results = search.search_passages("bank account fees")

    assert results

    for passage in results:
        original = search.chunks[passage.chunk_id]

        assert passage.text == original.text
        assert passage.version_id == original.version_id
        assert passage.heading_path == original.heading
        assert passage.position == original.position
        assert passage.facet_id == ""


def test_empty_query(search):
    assert search.search_passages("") == []


def test_invalid_k(search):
    assert search.search_passages("fees", k=0) == []


@pytest.mark.parametrize(
    "query",
    ["monthly fees", "non-sufficient funds", "How do I avoid ATM fees?", "overdraft protection"],
)
def test_ranking_is_exact(search, query):
    """NFR-07: every chunk is scored, in the same order as brute-force cosine similarity."""
    chunks = list(search.chunks.values())
    doc_vectors = np.array(search.embedding_function([c.text for c in chunks]))
    query_vector = np.array(search.embedding_function([query]))[0]
    doc_vectors /= np.linalg.norm(doc_vectors, axis=1, keepdims=True)
    query_vector /= np.linalg.norm(query_vector)
    similarities = doc_vectors @ query_vector
    expected = sorted(
        ((round(float(s), 6), c.chunk_id) for s, c in zip(similarities, chunks, strict=True)),
        key=lambda pair: (-pair[0], pair[1]),
    )
    expected = [pair for pair in expected if pair[0] > 0]

    results = search.search_passages(query, k=len(chunks))

    assert [p.chunk_id for p in results] == [chunk_id for _, chunk_id in expected]
    for passage, (score, _) in zip(results, expected, strict=True):
        assert passage.score == pytest.approx(score, abs=1e-5)


def test_repeatable_across_indexes(search, snapshot_store):
    """NFR-07: a second, separately built index returns identical results."""
    other = ChromaPassageSearch(snapshot_store)
    other.rebuild(snapshot_store.active_version().version_id)

    for query in ["monthly fees", "NSF fees", "compare packages", "electronic alerts"]:
        first = [(p.chunk_id, p.score) for p in search.search_passages(query, k=5)]
        second = [(p.chunk_id, p.score) for p in other.search_passages(query, k=5)]
        assert first == second


# --- No model needed ---


def test_ties_broken_by_chunk_id(tmp_path):
    store = _toy_store(tmp_path, ["delta", "alpha", "charlie", "bravo"])
    engine = ChromaPassageSearch(store, embedding_function=ConstantEmbedding())
    engine.rebuild(TOY_VERSION)

    results = engine.search_passages("anything", k=2)

    assert [p.chunk_id for p in results] == [f"{TOY_VERSION}-0000", f"{TOY_VERSION}-0001"]
    assert all(p.score == 1.0 for p in results)


def test_empty_index(tmp_path):
    store = KnowledgeStore(tmp_path / "empty.sqlite")
    store.initialize()

    engine = ChromaPassageSearch(store, embedding_function=ConstantEmbedding())
    engine.rebuild("nonexistent")

    assert engine.search_passages("fees") == []


def test_missing_model_fails_closed_without_download(tmp_path, monkeypatch):
    """NFR-06: a run never downloads the model; it stops with the setup command."""

    def no_download(*args, **kwargs):
        raise AssertionError("search tried to download the embedding model")

    monkeypatch.setattr(ONNXMiniLM_L6_V2, "DOWNLOAD_PATH", tmp_path / "empty-model-dir")
    monkeypatch.setattr(ONNXMiniLM_L6_V2, "_download", no_download)
    store = _toy_store(tmp_path, ["fees"])

    with pytest.raises(EmbeddingModelMissing, match="--download"):
        ChromaPassageSearch(store)


def test_build_search_picks_backend(tmp_path, monkeypatch):
    monkeypatch.setattr(chroma_search, "local_embedding_function", ConstantEmbedding)
    store = _toy_store(tmp_path, ["fees"])

    assert isinstance(build_search(store, "tfidf"), PassageSearch)
    assert isinstance(build_search(store, "chroma"), ChromaPassageSearch)
    with pytest.raises(ValueError, match="SEARCH_BACKEND"):
        build_search(store, "bm25")


def test_settings_default_to_chroma(monkeypatch):
    monkeypatch.delenv("SEARCH_BACKEND")
    assert Settings().search_backend == "chroma"

    monkeypatch.setenv("SEARCH_BACKEND", "tfidf")
    assert Settings().search_backend == "tfidf"


def test_app_pipeline_uses_chroma_when_selected(tmp_path, monkeypatch):
    pytest.importorskip("streamlit")
    monkeypatch.setattr(chroma_search, "local_embedding_function", ConstantEmbedding)
    monkeypatch.setenv("SEARCH_BACKEND", "chroma")
    monkeypatch.syspath_prepend(str(REPO_ROOT / "app"))
    sys.modules.pop("backend", None)
    from backend import build_pipeline

    p = build_pipeline(tmp_path / "kb.sqlite")

    assert isinstance(p["retriever"].search, ChromaPassageSearch)
    assert p["retriever"].search.collection.count() == len(p["retriever"].search.chunks)
