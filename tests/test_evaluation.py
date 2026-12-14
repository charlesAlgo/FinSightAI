"""Evaluation metric regressions without model dependencies."""

from types import SimpleNamespace

from finsight.evaluation import evaluate, recall_at_3


def test_recall_at_3_counts_unique_hits_and_caps_rank():
    assert recall_at_3(["a", "a", "b", "c"], ["a", "b", "c", "d"]) == 0.5


def test_evaluation_uses_rewritten_queries_and_same_labels():
    class Search:
        def search_passages(self, query, k=3):
            ids = ["a", "b"] if query == "rewritten" else ["z", "a"]
            return [SimpleNamespace(chunk_id=i, score=1.0) for i in ids[:k]]

    labels = {
        "questions": [
            {
                "id": "q",
                "question": "original",
                "facets": [{"facet_id": "f", "relevant_chunk_ids": ["a", "b"]}],
            }
        ]
    }
    results = evaluate(Search(), labels, lambda _: {"f": ["rewritten"]})
    assert results["baseline_average"] == 0.5
    assert results["rewrite_average"] == 1.0
