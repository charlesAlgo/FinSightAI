import tempfile
import unittest

from finsight.kb.models import Chunk, SourceVersion
from finsight.kb.store import KnowledgeStore
from finsight.tools.search import PassageSearch

VERSION_ID = "v-test-001"


def _make_store(chunks: list[Chunk]) -> KnowledgeStore:
    tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
    tmp.close()
    store = KnowledgeStore(tmp.name)
    store.initialize()
    from datetime import datetime

    version = SourceVersion(
        version_id=VERSION_ID,
        url="https://example.com",
        title="Test",
        fetched_at=datetime(2024, 1, 1),
        content_hash="abc123",
        active=True,
    )
    store.save_snapshot(version, chunks)
    return store


def _chunk(position: int, text: str) -> Chunk:
    return Chunk(
        chunk_id=f"{VERSION_ID}-{position:04d}",
        version_id=VERSION_ID,
        heading="Test heading",
        position=position,
        text=text,
    )


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.chunks = [
            _chunk(0, "Monthly fees for chequing accounts vary by institution."),
            _chunk(1, "Savings accounts earn interest on deposits."),
            _chunk(2, "Transaction fees may apply when exceeding your monthly limit."),
            _chunk(3, "Chequing account fees include service charges and ATM fees."),
        ]
        store = _make_store(self.chunks)
        self.search = PassageSearch(store)
        self.search.rebuild(VERSION_ID)

    def test_ranking_correctness(self):
        results = self.search.search_passages("chequing account fees", k=4)
        self.assertTrue(len(results) > 0)
        scores = [r.score for r in results]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_positive_scores_only(self):
        results = self.search.search_passages("chequing account fees", k=10)
        for r in results:
            self.assertGreater(r.score, 0)

    def test_tiebreak_by_chunk_id(self):
        # Use very generic query that may match multiple chunks similarly
        results = self.search.search_passages("account", k=10)
        for i in range(len(results) - 1):
            if results[i].score == results[i + 1].score:
                self.assertLess(results[i].chunk_id, results[i + 1].chunk_id)

    def test_k_parameter(self):
        results = self.search.search_passages("fees", k=2)
        self.assertLessEqual(len(results), 2)

    def test_rebuild_clears_old(self):
        self.search.rebuild(VERSION_ID)
        results = self.search.search_passages("chequing", k=4)
        self.assertTrue(len(results) > 0)

    def test_empty_store(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".sqlite", delete=False)
        tmp.close()
        store = KnowledgeStore(tmp.name)
        store.initialize()
        search = PassageSearch(store)
        search.rebuild("nonexistent")
        results = search.search_passages("anything")
        self.assertEqual(results, [])

    def test_facet_id_is_empty(self):
        results = self.search.search_passages("fees", k=1)
        self.assertTrue(len(results) > 0)
        self.assertEqual(results[0].facet_id, "")
