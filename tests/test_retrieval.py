import json
import unittest
from unittest.mock import MagicMock, patch

from finsight.agents.retrieval import RetrievalAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Facet, IssueType, Passage, ReviewIssue, Verdict
from finsight.tools.search import PassageSearch

VERSION_ID = "v-test-001"


def _passage(chunk_id: str, facet_id: str = "", score: float = 0.5) -> Passage:
    return Passage(
        chunk_id=chunk_id,
        version_id=VERSION_ID,
        heading_path="Heading",
        position=0,
        text=f"Text for {chunk_id}.",
        score=score,
        facet_id=facet_id,
    )


def _facets():
    return [
        Facet(facet_id="F1", description="Monthly fees", answerable=True),
        Facet(facet_id="F2", description="Transaction limits", answerable=True),
    ]


def _base_state(**overrides):
    state = {
        "question": "What are chequing fees?",
        "model_calls": 0,
        "facets": _facets(),
        "evidence": [],
        "retrieval_count": 0,
        "verdict": None,
    }
    state.update(overrides)
    return state


class RetrievalTests(unittest.TestCase):
    def _agent(self, search_results=None, max_evidence=8):
        search = MagicMock(spec=PassageSearch)
        if search_results is None:
            search_results = [_passage(f"{VERSION_ID}-0001")]
        search.search_passages.return_value = search_results
        return RetrievalAgent(search=search, max_model_calls=12, max_evidence=max_evidence), search

    def test_normal_retrieval(self):
        agent, search = self._agent()
        queries = {"F1": ["monthly fees"], "F2": ["transaction limits"]}
        filter_result = {"relevant_chunk_ids": [f"{VERSION_ID}-0001"]}
        responses = [json.dumps({"queries": queries}), json.dumps(filter_result)]
        with patch.object(LLMClient, "chat", side_effect=responses):
            state = _base_state()
            result = agent.run(state)
        self.assertIn("evidence", result)
        self.assertIn("queries", result)
        self.assertEqual(result["retrieval_count"], 0)  # First retrieval doesn't increment

    def test_evidence_cap(self):
        passages = [_passage(f"{VERSION_ID}-{i:04d}", score=0.9 - i * 0.01) for i in range(10)]
        agent, search = self._agent(search_results=passages, max_evidence=3)
        queries = {"F1": ["fees"], "F2": ["limits"]}
        all_ids = [p.chunk_id for p in passages]
        responses = [
            json.dumps({"queries": queries}),
            json.dumps({"relevant_chunk_ids": all_ids}),
        ]
        with patch.object(LLMClient, "chat", side_effect=responses):
            result = agent.run(_base_state())
        self.assertLessEqual(len(result["evidence"]), 3)

    def test_re_retrieval_increments_count(self):
        agent, search = self._agent()
        verdict = Verdict(
            approved=False,
            issues=[
                ReviewIssue(
                    claim_id="C1",
                    issue_type=IssueType.MISSING_EVIDENCE,
                    feedback="Need more.",
                )
            ],
            missing_facets=["F2"],
            supported_claim_ids=["C1"],
        )
        queries = {"F2": ["transaction limits"]}
        filter_result = {"relevant_chunk_ids": [f"{VERSION_ID}-0001"]}
        responses = [json.dumps({"queries": queries}), json.dumps(filter_result)]
        with patch.object(LLMClient, "chat", side_effect=responses):
            result = agent.run(_base_state(verdict=verdict))
        self.assertEqual(result["retrieval_count"], 1)

    def test_budget_exhausted(self):
        agent, _ = self._agent()
        result = agent.run(_base_state(model_calls=12))
        self.assertEqual(result["model_calls"], 12)
        self.assertEqual(result["evidence"], [])

    def test_model_failure_on_rewrite(self):
        agent, _ = self._agent()
        with patch.object(LLMClient, "chat", side_effect=ModelFailure("fail")):
            result = agent.run(_base_state())
        self.assertEqual(result["evidence"], [])

    def test_dedup_by_chunk_id(self):
        agent, search = self._agent(search_results=[_passage(f"{VERSION_ID}-0001", score=0.9)])
        existing = [_passage(f"{VERSION_ID}-0001", facet_id="F1", score=0.5)]
        queries = {"F1": ["fees"], "F2": ["limits"]}
        responses = [
            json.dumps({"queries": queries}),
            json.dumps({"relevant_chunk_ids": [f"{VERSION_ID}-0001"]}),
        ]
        with patch.object(LLMClient, "chat", side_effect=responses):
            result = agent.run(_base_state(evidence=existing))
        chunk_ids = [p.chunk_id for p in result["evidence"]]
        self.assertEqual(len(chunk_ids), len(set(chunk_ids)))
