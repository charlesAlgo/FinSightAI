import json
import runpy
import sys
from pathlib import Path

import pytest

from finsight.agents.retrieval import QueryRewrite
from finsight.eval_retrieval import (
    Labels,
    average_recall,
    baseline_queries,
    generate_rewrites,
    load_labels,
    recall_at_k,
    retrieve,
    rewritten_queries,
    score_facets,
)
from finsight.kb.ingest import load_snapshot
from finsight.kb.store import KnowledgeStore
from finsight.llm.client import ModelFailure
from finsight.models import Passage
from finsight.tools.search import PassageSearch

REPO_ROOT = Path(__file__).resolve().parents[1]
LABELS = REPO_ROOT / "eval" / "labels.json"
CHUNKS = REPO_ROOT / "data" / "snapshot" / "chunks.json"


def _labels(*facets: tuple[str, list[str]]) -> Labels:
    return Labels.model_validate(
        {
            "version_id": "v",
            "status": "draft",
            "questions": [
                {
                    "question_id": "Q1",
                    "question": "What fees apply?",
                    "facets": [
                        {"facet_id": fid, "description": f"facet {fid}", "relevant_chunk_ids": ids}
                        for fid, ids in facets
                    ],
                }
            ],
        }
    )


class ScriptedSearch:
    """Returns fixed chunk IDs per query, best first."""

    def __init__(self, results: dict[str, list[str]]):
        self.results = results
        self.queries: list[tuple[str, int]] = []

    def rebuild(self, version_id: str) -> None:
        pass

    def search_passages(self, query: str, k: int = 3) -> list[Passage]:
        self.queries.append((query, k))
        return [
            Passage(
                chunk_id=cid,
                version_id="v",
                heading_path="h",
                position=0,
                text="t",
                score=0.5,
                facet_id="",
            )
            for cid in self.results.get(query, [])[:k]
        ]


# --- The metric ---


def test_recall_at_k():
    assert recall_at_k({"a", "b", "x"}, {"a", "b"}) == 1.0
    assert recall_at_k({"a", "x"}, {"a", "b"}) == 0.5
    assert recall_at_k(set(), {"a"}) == 0.0


def test_recall_needs_relevant_chunks():
    with pytest.raises(ValueError):
        recall_at_k({"a"}, set())


def test_retrieve_unions_top_k_of_each_query():
    search = ScriptedSearch({"q1": ["a", "b", "c", "d"], "q2": ["c", "e"]})

    assert retrieve(search, ["q1", "q2"], k=3) == {"a", "b", "c", "e"}
    assert search.queries == [("q1", 3), ("q2", 3)]


def test_baseline_uses_the_original_question():
    labels = _labels(("F1", ["a"]), ("F2", ["b"]))
    search = ScriptedSearch({"What fees apply?": ["a", "x", "y"]})

    scores = score_facets(search, labels, baseline_queries, k=3)

    assert [(s.facet_id, s.recall) for s in scores] == [("F1", 1.0), ("F2", 0.0)]
    assert average_recall(scores) == 0.5


def test_rewritten_queries_are_scored_per_facet():
    labels = _labels(("F1", ["a", "b"]), ("F2", ["c"]))
    search = ScriptedSearch({"fee one": ["a"], "fee two": ["b"], "limit": ["x"]})
    rewrites = {"Q1": {"F1": ["fee one", "fee two"], "F2": ["limit"]}}

    scores = score_facets(search, labels, rewritten_queries(rewrites), k=3)

    assert [(s.facet_id, s.recall) for s in scores] == [("F1", 1.0), ("F2", 0.0)]


def test_missing_rewrite_scores_zero():
    labels = _labels(("F1", ["a"]))

    scores = score_facets(ScriptedSearch({}), labels, rewritten_queries({}), k=3)

    assert scores[0].recall == 0.0


def test_generate_rewrites_uses_the_retrieval_prompt_and_records_failures():
    labels = Labels.model_validate(
        {
            "version_id": "v",
            "status": "draft",
            "questions": [
                {
                    "question_id": qid,
                    "question": f"question {qid}",
                    "facets": [{"facet_id": "F1", "description": "d", "relevant_chunk_ids": ["a"]}],
                }
                for qid in ("Q1", "Q2")
            ],
        }
    )
    systems: list[str] = []

    class FakeClient:
        def __init__(self, remaining):
            assert remaining == 2

        def complete_json(self, system, user, schema):
            systems.append(system)
            assert schema is QueryRewrite
            if "question Q2" in user:
                raise ModelFailure("bad JSON")
            return QueryRewrite(queries={"F1": ["monthly fee"]})

    rewrites, failed = generate_rewrites(labels, client_factory=FakeClient)

    assert rewrites == {"Q1": {"F1": ["monthly fee"]}}
    assert list(failed) == ["Q2"]
    assert "bad JSON" in failed["Q2"]
    assert all("Task 1: Query Rewriting" in s for s in systems)


# --- The labels file ---


def test_labels_file_is_valid():
    labels = load_labels(LABELS)
    chunks = json.loads(CHUNKS.read_text(encoding="utf-8"))
    chunk_ids = {c["chunk_id"] for c in chunks}

    assert labels.version_id == chunks[0]["version_id"]
    question_ids = [q.question_id for q in labels.questions]
    assert len(question_ids) == len(set(question_ids))
    for question in labels.questions:
        facet_ids = [f.facet_id for f in question.facets]
        assert len(facet_ids) == len(set(facet_ids)), question.question_id
        for facet in question.facets:
            assert set(facet.relevant_chunk_ids) <= chunk_ids, (question.question_id, facet)


def test_case_1_is_labelled():
    labels = load_labels(LABELS)
    questions = {q.question.lower(): q for q in labels.questions}
    case_1 = next(q for text, q in questions.items() if "pay-per-transaction" in text)

    assert len(case_1.facets) == 3


def test_baseline_runs_on_the_snapshot(tmp_path):
    labels = load_labels(LABELS)
    db_path = tmp_path / "kb.sqlite"
    load_snapshot(REPO_ROOT / "data" / "snapshot", db_path)
    store = KnowledgeStore(db_path)
    search = PassageSearch(store)
    search.rebuild(store.active_version().version_id)

    scores = score_facets(search, labels, baseline_queries, k=3)

    assert len(scores) == sum(len(q.facets) for q in labels.questions)
    assert all(0.0 <= s.recall <= 1.0 for s in scores)
    assert all(len(s.retrieved) <= 3 for s in scores)


# --- The command line ---


def test_run_eval_without_rewriting(embedding_model, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["run_eval.py", "--suite", "retrieval", "--no-rewrite"])

    runpy.run_path(str(REPO_ROOT / "eval" / "run_eval.py"), run_name="__main__")

    out = capsys.readouterr().out
    assert "| TF-IDF (baseline) |" in out
    assert "| Embeddings (ChromaDB) |" in out
    assert "With query rewriting" not in out
