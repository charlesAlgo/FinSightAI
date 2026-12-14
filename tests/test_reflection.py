import json
import unittest
from unittest.mock import patch

from finsight.agents.reflection import ReflectionAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import (
    Claim,
    Draft,
    Facet,
    IssueType,
    Passage,
    Verdict,
)

VERSION_ID = "v-test-001"


def _evidence():
    return [
        Passage(
            chunk_id=f"{VERSION_ID}-0001",
            version_id=VERSION_ID,
            heading_path="Fees",
            position=1,
            text="Monthly fees vary.",
            score=0.8,
            facet_id="F1",
        ),
    ]


def _facets():
    return [
        Facet(facet_id="F1", description="Monthly fees", answerable=True),
        Facet(facet_id="F2", description="Transaction limits", answerable=True),
    ]


def _draft():
    return Draft(
        claims=[
            Claim(
                claim_id="C1",
                facet_id="F1",
                text="Monthly fees vary by account type.",
                chunk_ids=[f"{VERSION_ID}-0001"],
            ),
        ],
        gaps=["Transaction limits"],
    )


def _verdict_json(**overrides):
    data = {
        "approved": True,
        "issues": [],
        "missing_facets": [],
        "supported_claim_ids": ["C1"],
    }
    data.update(overrides)
    return json.dumps(data)


def _base_state(**overrides):
    state = {
        "question": "What are chequing fees?",
        "model_calls": 0,
        "facets": _facets(),
        "evidence": _evidence(),
        "draft": _draft(),
        "verdict": None,
    }
    state.update(overrides)
    return state


class ReflectionTests(unittest.TestCase):
    def test_approved(self):
        with patch.object(LLMClient, "chat", return_value=_verdict_json()):
            result = ReflectionAgent().run(_base_state(facets=_facets()[:1]))
        self.assertIsInstance(result["verdict"], Verdict)
        self.assertTrue(result["verdict"].approved)

    def test_uncited_issue(self):
        v = _verdict_json(
            approved=False,
            issues=[{"claim_id": "C1", "issue_type": "UNCITED", "feedback": "No citation."}],
            supported_claim_ids=[],
        )
        with patch.object(LLMClient, "chat", return_value=v):
            result = ReflectionAgent().run(_base_state())
        self.assertFalse(result["verdict"].approved)
        self.assertEqual(result["verdict"].issues[0].issue_type, IssueType.UNCITED)

    def test_unsupported_issue(self):
        v = _verdict_json(
            approved=False,
            issues=[{"claim_id": "C1", "issue_type": "UNSUPPORTED", "feedback": "Not supported."}],
            supported_claim_ids=[],
        )
        with patch.object(LLMClient, "chat", return_value=v):
            result = ReflectionAgent().run(_base_state())
        self.assertEqual(result["verdict"].issues[0].issue_type, IssueType.UNSUPPORTED)

    def test_overstated_issue(self):
        v = _verdict_json(
            approved=False,
            issues=[{"claim_id": "C1", "issue_type": "OVERSTATED", "feedback": "Overstated."}],
            supported_claim_ids=[],
        )
        with patch.object(LLMClient, "chat", return_value=v):
            result = ReflectionAgent().run(_base_state())
        self.assertEqual(result["verdict"].issues[0].issue_type, IssueType.OVERSTATED)

    def test_missing_evidence_issue(self):
        v = _verdict_json(
            approved=False,
            issues=[
                {
                    "claim_id": "C1",
                    "issue_type": "MISSING_EVIDENCE",
                    "feedback": "Need more evidence.",
                }
            ],
            missing_facets=["F2"],
            supported_claim_ids=[],
        )
        with patch.object(LLMClient, "chat", return_value=v):
            result = ReflectionAgent().run(_base_state())
        self.assertEqual(result["verdict"].issues[0].issue_type, IssueType.MISSING_EVIDENCE)
        self.assertIn("F2", result["verdict"].missing_facets)

    def test_supported_claim_ids(self):
        v = _verdict_json(supported_claim_ids=["C1"])
        with patch.object(LLMClient, "chat", return_value=v):
            result = ReflectionAgent().run(_base_state())
        self.assertIn("C1", result["verdict"].supported_claim_ids)

    def test_budget_exhausted(self):
        result = ReflectionAgent().run(_base_state(model_calls=12))
        self.assertFalse(result["verdict"].approved)
        self.assertEqual(result["model_calls"], 12)

    def test_model_failure(self):
        with patch.object(LLMClient, "chat", side_effect=ModelFailure("fail")):
            result = ReflectionAgent().run(_base_state())
        self.assertFalse(result["verdict"].approved)
        self.assertEqual(result["verdict"].issues, [])
