import unittest

from finsight.models import Claim, Draft, Facet, IssueType, ReviewIssue, Verdict
from finsight.reflection_metrics import (
    aggregate_reflection_metrics,
    compute_reflection_metrics,
)

VERSION_ID = "v-test-001"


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
            Claim(
                claim_id="C2",
                facet_id="F2",
                text="Some accounts limit monthly transactions.",
                chunk_ids=[f"{VERSION_ID}-0002"],
            ),
        ]
    )


def _verdict(approved=True, supported=None, issues=None, missing=None):
    return Verdict(
        approved=approved,
        issues=issues or [],
        missing_facets=missing or [],
        supported_claim_ids=supported if supported is not None else ["C1", "C2"],
    )


class ReflectionMetricsTests(unittest.TestCase):
    def test_full_support_is_release_ready(self):
        metrics = compute_reflection_metrics(_draft(), _verdict(), _facets())
        self.assertEqual(metrics.claims, 2)
        self.assertEqual(metrics.claim_support_rate, 1.0)
        self.assertEqual(metrics.facet_coverage, 1.0)
        self.assertTrue(metrics.release_ready)

    def test_partial_support_is_not_release_ready(self):
        verdict = _verdict(approved=False, supported=["C1"])
        metrics = compute_reflection_metrics(_draft(), verdict, _facets())
        self.assertEqual(metrics.supported_claims, 1)
        self.assertEqual(metrics.claim_support_rate, 0.5)
        self.assertEqual(metrics.facet_coverage, 0.5)
        self.assertFalse(metrics.release_ready)

    def test_uncovered_facet_blocks_release(self):
        draft = Draft(claims=[_draft().claims[0]])
        metrics = compute_reflection_metrics(
            draft, _verdict(supported=["C1"]), _facets()
        )
        self.assertEqual(metrics.covered_facets, 1)
        self.assertEqual(metrics.facet_coverage, 0.5)
        self.assertFalse(metrics.release_ready)

    def test_issue_counts_and_unresolved(self):
        issues = [
            ReviewIssue(
                claim_id="C1",
                issue_type=IssueType.OVERSTATED,
                feedback="Too strong.",
            ),
            ReviewIssue(
                claim_id="C2",
                issue_type=IssueType.MISSING_EVIDENCE,
                feedback="Need source.",
            ),
        ]
        verdict = _verdict(approved=False, supported=[], issues=issues)
        metrics = compute_reflection_metrics(_draft(), verdict, _facets())
        self.assertEqual(metrics.unresolved_issues, 2)
        self.assertEqual(metrics.issue_counts[IssueType.OVERSTATED.value], 1)
        self.assertEqual(metrics.issue_counts[IssueType.UNCITED.value], 0)
        self.assertFalse(metrics.release_ready)

    def test_missing_draft_scores_zero(self):
        metrics = compute_reflection_metrics(None, None, _facets())
        self.assertEqual(metrics.claims, 0)
        self.assertEqual(metrics.claim_support_rate, 0.0)
        self.assertFalse(metrics.release_ready)

    def test_revisions_are_recorded(self):
        metrics = compute_reflection_metrics(
            _draft(), _verdict(), _facets(), revisions_used=2
        )
        self.assertEqual(metrics.revisions_used, 2)
        self.assertTrue(metrics.release_ready)

    def test_aggregate(self):
        runs = [
            compute_reflection_metrics(_draft(), _verdict(), _facets()),
            compute_reflection_metrics(
                _draft(),
                _verdict(approved=False, supported=["C1"]),
                _facets(),
                revisions_used=1,
            ),
        ]
        summary = aggregate_reflection_metrics(runs)
        self.assertEqual(summary["runs"], 2)
        self.assertEqual(summary["claim_support_rate"], 0.75)
        self.assertEqual(summary["facet_coverage"], 0.75)
        self.assertEqual(summary["first_pass_release_rate"], 0.5)
        self.assertEqual(summary["mean_revisions"], 0.5)

    def test_empty_aggregate(self):
        summary = aggregate_reflection_metrics([])
        self.assertEqual(summary["runs"], 0)
        self.assertEqual(summary["claim_support_rate"], 0.0)
