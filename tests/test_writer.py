import json
import unittest
from unittest.mock import patch

from finsight.agents.writer import WriterAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import (
    Claim,
    Draft,
    Facet,
    IssueType,
    Passage,
    ReviewIssue,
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


def _draft_json(**overrides):
    data = {
        "claims": [
            {
                "claim_id": "C1",
                "facet_id": "F1",
                "text": "Monthly fees vary by account type.",
                "chunk_ids": [f"{VERSION_ID}-0001"],
            }
        ],
        "gaps": ["Transaction limits"],
    }
    data.update(overrides)
    return json.dumps(data)


def _base_state(**overrides):
    state = {
        "question": "What are chequing fees?",
        "model_calls": 0,
        "facets": _facets(),
        "evidence": _evidence(),
        "draft": None,
        "verdict": None,
        "revision_count": 0,
    }
    state.update(overrides)
    return state


class WriterTests(unittest.TestCase):
    def test_first_draft(self):
        with patch.object(LLMClient, "chat", return_value=_draft_json()):
            result = WriterAgent().run(_base_state())
        self.assertIsInstance(result["draft"], Draft)
        self.assertEqual(result["revision_count"], 0)
        self.assertEqual(len(result["draft"].claims), 1)

    def test_gaps_present(self):
        with patch.object(LLMClient, "chat", return_value=_draft_json()):
            result = WriterAgent().run(_base_state())
        self.assertIn("Transaction limits", result["draft"].gaps)

    def test_revision_increments_count(self):
        existing_draft = Draft(
            claims=[
                Claim(
                    claim_id="C1",
                    facet_id="F1",
                    text="Old claim.",
                    chunk_ids=[f"{VERSION_ID}-0001"],
                )
            ],
            gaps=[],
        )
        verdict = Verdict(
            approved=False,
            issues=[
                ReviewIssue(
                    claim_id="C1",
                    issue_type=IssueType.OVERSTATED,
                    feedback="Tone down the claim.",
                )
            ],
            missing_facets=[],
            supported_claim_ids=[],
        )
        with patch.object(LLMClient, "chat", return_value=_draft_json()):
            result = WriterAgent().run(
                _base_state(draft=existing_draft, verdict=verdict, revision_count=0)
            )
        self.assertEqual(result["revision_count"], 1)

    def test_budget_exhausted(self):
        result = WriterAgent().run(_base_state(model_calls=12))
        self.assertEqual(result["model_calls"], 12)

    def test_model_failure(self):
        with patch.object(LLMClient, "chat", side_effect=ModelFailure("fail")):
            result = WriterAgent().run(_base_state())
        self.assertIsNone(result["draft"])
        self.assertEqual(result["revision_count"], 0)
