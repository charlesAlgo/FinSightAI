"""Graph router, end-node, and integration tests.

Routers are plain Python — no FakeLLM needed.
Integration tests use stub agents that return fixed dicts.
"""

import unittest

from finsight.config import Settings
from finsight.graph import (
    build_graph,
    limitation_node,
    release_node,
    route_after_plan,
    route_after_retrieve,
    route_after_review,
)
from finsight.models import (
    Claim,
    Draft,
    Facet,
    FinalResponse,
    IssueType,
    Passage,
    ReviewIssue,
    Verdict,
)

VERSION_ID = "v-test-001"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _facets(n=2):
    return [
        Facet(facet_id=f"F{i}", description=f"Facet {i}", answerable=True) for i in range(1, n + 1)
    ]


def _evidence(n=2):
    return [
        Passage(
            chunk_id=f"{VERSION_ID}-{i:04d}",
            version_id=VERSION_ID,
            heading_path=f"Section {i}",
            position=i,
            text=f"Evidence {i}.",
            score=0.9 - i * 0.1,
            facet_id=f"F{i + 1}",
        )
        for i in range(n)
    ]


def _draft(evidence=None):
    if evidence is None:
        evidence = _evidence()
    return Draft(
        claims=[
            Claim(
                claim_id=f"C{i + 1}",
                facet_id=f"F{i + 1}",
                text=f"Claim {i + 1} text.",
                chunk_ids=[evidence[i].chunk_id],
            )
            for i in range(len(evidence))
        ],
        gaps=[],
    )


def _verdict(approved=True, issues=None, missing_facets=None, supported=None):
    return Verdict(
        approved=approved,
        issues=issues or [],
        missing_facets=missing_facets or [],
        supported_claim_ids=supported or ["C1", "C2"],
    )


# ---------------------------------------------------------------------------
# Router tests — 12 rows from ARCHITECTURE.md §3.1
# ---------------------------------------------------------------------------


class RouteAfterPlanTests(unittest.TestCase):
    """3 rows: budget, not answerable, answerable."""

    def test_budget_reached(self):
        state = {"model_calls": 12, "answerable": True, "facets": _facets()}
        self.assertEqual(route_after_plan(state), "limitation")

    def test_not_answerable(self):
        state = {"model_calls": 1, "answerable": False, "facets": []}
        self.assertEqual(route_after_plan(state), "limitation")

    def test_answerable_with_facets(self):
        state = {"model_calls": 1, "answerable": True, "facets": _facets()}
        self.assertEqual(route_after_plan(state), "retrieve")


class RouteAfterRetrieveTests(unittest.TestCase):
    """3 rows: budget, empty evidence, has evidence."""

    def test_budget_reached(self):
        state = {"model_calls": 12, "evidence": _evidence()}
        self.assertEqual(route_after_retrieve(state), "limitation")

    def test_empty_evidence(self):
        state = {"model_calls": 2, "evidence": []}
        self.assertEqual(route_after_retrieve(state), "limitation")

    def test_has_evidence(self):
        state = {"model_calls": 2, "evidence": _evidence()}
        self.assertEqual(route_after_retrieve(state), "write")


class RouteAfterReviewTests(unittest.TestCase):
    """6 rows: budget, approved, missing_evidence+retrieval<1, issues+revision<2,
    limits reached (retrieval), limits reached (revision)."""

    def test_budget_reached(self):
        state = {"model_calls": 12, "verdict": _verdict(approved=False)}
        self.assertEqual(route_after_review(state), "limitation")

    def test_approved(self):
        state = {"model_calls": 5, "verdict": _verdict(approved=True)}
        self.assertEqual(route_after_review(state), "release")

    def test_missing_evidence_re_retrieve(self):
        v = _verdict(
            approved=False,
            issues=[
                ReviewIssue(
                    claim_id="C1",
                    issue_type=IssueType.MISSING_EVIDENCE,
                    feedback="Need more.",
                )
            ],
        )
        state = {"model_calls": 5, "verdict": v, "retrieval_count": 0, "revision_count": 0}
        self.assertEqual(route_after_review(state), "retrieve")

    def test_issues_revise(self):
        v = _verdict(
            approved=False,
            issues=[
                ReviewIssue(
                    claim_id="C1",
                    issue_type=IssueType.UNSUPPORTED,
                    feedback="Fix it.",
                )
            ],
        )
        state = {"model_calls": 5, "verdict": v, "retrieval_count": 0, "revision_count": 0}
        self.assertEqual(route_after_review(state), "write")

    def test_retrieval_limit_reached(self):
        v = _verdict(
            approved=False,
            issues=[
                ReviewIssue(
                    claim_id="C1",
                    issue_type=IssueType.MISSING_EVIDENCE,
                    feedback="Need more.",
                )
            ],
        )
        state = {"model_calls": 5, "verdict": v, "retrieval_count": 1, "revision_count": 2}
        self.assertEqual(route_after_review(state), "limitation")

    def test_revision_limit_reached(self):
        v = _verdict(
            approved=False,
            issues=[
                ReviewIssue(
                    claim_id="C1",
                    issue_type=IssueType.UNSUPPORTED,
                    feedback="Fix it.",
                )
            ],
        )
        state = {"model_calls": 5, "verdict": v, "retrieval_count": 1, "revision_count": 2}
        self.assertEqual(route_after_review(state), "limitation")


# ---------------------------------------------------------------------------
# End-node tests
# ---------------------------------------------------------------------------


class ReleaseNodeTests(unittest.TestCase):
    def test_release_builds_citations(self):
        ev = _evidence()
        draft = _draft(ev)
        state = {
            "draft": draft,
            "evidence": ev,
            "snapshot_version_id": VERSION_ID,
        }
        result = release_node(state)
        self.assertEqual(result["status"], "released")
        fr = result["final_response"]
        self.assertIsInstance(fr, FinalResponse)
        self.assertEqual(fr.status, "released")
        self.assertEqual(len(fr.citations), 2)
        self.assertEqual(fr.limitations, [])
        self.assertIn("Claim 1", fr.answer_text)


class LimitationNodeTests(unittest.TestCase):
    def test_limitation_filters_to_supported(self):
        ev = _evidence()
        draft = _draft(ev)
        verdict = _verdict(approved=False, supported=["C1"])
        state = {
            "draft": draft,
            "evidence": ev,
            "verdict": verdict,
            "snapshot_version_id": VERSION_ID,
            "scope_note": "Partial answer.",
        }
        result = limitation_node(state)
        self.assertEqual(result["status"], "limited")
        fr = result["final_response"]
        self.assertIn("Claim 1", fr.answer_text)
        self.assertNotIn("Claim 2", fr.answer_text)
        self.assertEqual(len(fr.citations), 1)

    def test_limitation_no_draft(self):
        state = {
            "draft": None,
            "evidence": [],
            "verdict": None,
            "snapshot_version_id": VERSION_ID,
            "scope_note": "",
        }
        result = limitation_node(state)
        fr = result["final_response"]
        self.assertEqual(fr.answer_text, "")
        self.assertIn("could not produce", fr.limitations[0])


# ---------------------------------------------------------------------------
# Integration tests — stub agents, real graph
# ---------------------------------------------------------------------------


class _StubAgent:
    def __init__(self, return_val):
        self._return_val = return_val

    def run(self, state):
        return self._return_val


class GraphIntegrationTests(unittest.TestCase):
    def test_happy_path(self):
        """plan → retrieve → write → review(approved) → release"""
        ev = _evidence()
        draft = _draft(ev)
        verdict = _verdict(approved=True, supported=["C1", "C2"])

        planner = _StubAgent(
            {
                "facets": _facets(),
                "answerable": True,
                "scope_note": "In scope.",
                "model_calls": 1,
            }
        )
        retriever = _StubAgent(
            {
                "queries": {"F1": ["q1"], "F2": ["q2"]},
                "evidence": ev,
                "retrieval_count": 0,
                "model_calls": 3,
            }
        )
        writer = _StubAgent(
            {
                "draft": draft,
                "revision_count": 0,
                "model_calls": 4,
            }
        )
        reflector = _StubAgent(
            {
                "verdict": verdict,
                "model_calls": 5,
            }
        )

        settings = Settings()
        graph = build_graph(planner, retriever, writer, reflector, settings)
        initial = {
            "run_id": "test-run",
            "question": "What are chequing fees?",
            "snapshot_version_id": VERSION_ID,
            "facets": [],
            "answerable": False,
            "scope_note": "",
            "queries": {},
            "evidence": [],
            "draft": None,
            "verdict": None,
            "revision_count": 0,
            "retrieval_count": 0,
            "model_calls": 0,
            "status": "running",
            "final_response": None,
            "trace": [],
        }
        config = {"configurable": {"thread_id": "test"}}
        result = graph.invoke(initial, config=config, recursion_limit=20)
        self.assertEqual(result["status"], "released")
        self.assertIsNotNone(result["final_response"])
        self.assertEqual(result["final_response"].status, "released")

    def test_rejection_path(self):
        """plan(not answerable) → limitation"""
        planner = _StubAgent(
            {
                "facets": [],
                "answerable": False,
                "scope_note": "Out of scope.",
                "model_calls": 1,
            }
        )
        # These should never run, but provide stubs anyway
        retriever = _StubAgent({})
        writer = _StubAgent({})
        reflector = _StubAgent({})

        settings = Settings()
        graph = build_graph(planner, retriever, writer, reflector, settings)
        initial = {
            "run_id": "test-reject",
            "question": "What stock should I buy?",
            "snapshot_version_id": VERSION_ID,
            "facets": [],
            "answerable": False,
            "scope_note": "",
            "queries": {},
            "evidence": [],
            "draft": None,
            "verdict": None,
            "revision_count": 0,
            "retrieval_count": 0,
            "model_calls": 0,
            "status": "running",
            "final_response": None,
            "trace": [],
        }
        config = {"configurable": {"thread_id": "test-reject"}}
        result = graph.invoke(initial, config=config, recursion_limit=20)
        self.assertEqual(result["status"], "limited")
        self.assertIsNotNone(result["final_response"])
        self.assertEqual(result["final_response"].status, "limited")
