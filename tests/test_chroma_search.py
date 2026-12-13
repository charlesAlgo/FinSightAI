from pathlib import Path

import pytest

from finsight.kb.ingest import load_snapshot
from finsight.kb.store import KnowledgeStore
from finsight.models import Passage
from finsight.tools.chroma_search import ChromaPassageSearch


@pytest.fixture(scope="module")
def search(tmp_path_factory):
    db_path = tmp_path_factory.mktemp("kb") / "test.sqlite"

    load_snapshot(Path("data/snapshot"), db_path)

    store = KnowledgeStore(db_path)
    version = store.active_version()

    engine = ChromaPassageSearch(store)
    engine.rebuild(version.version_id)

    return engine


def test_index_created(search):
    assert search.collection is not None
    assert len(search.chunks) > 0
    assert search.collection.count() == len(search.chunks)


def test_relevant_passage(search):
    results = search.search_passages(
        "What happens if I exceed my transaction limit?",
        k=3,
    )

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


def test_empty_index(tmp_path):
    store = KnowledgeStore(tmp_path / "empty.sqlite")
    store.initialize()

    engine = ChromaPassageSearch(store)
    engine.rebuild("nonexistent")

    assert engine.search_passages("fees") == []
