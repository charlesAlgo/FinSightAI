"""The case runner reports reflection metrics for each run (docs/REFLECTION_METRICS.md)."""

import sys
from pathlib import Path

from finsight.models import Claim, Draft, Facet, IssueType, ReviewIssue, Verdict

# eval/run_cases.py imports app.backend, so the repository root must be importable
# (plain `pytest`, as in CI, does not add it).
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from eval.run_cases import reflection_metrics  # noqa: E402


def test_metrics_for_a_partial_answer():
    result = {
        "facets": [Facet(facet_id=f, description=f, answerable=True) for f in ("F1", "F2")],
        "draft": Draft(
            claims=[
                Claim(claim_id="C1", facet_id="F1", text="t", chunk_ids=["p1"]),
                Claim(claim_id="C2", facet_id="F2", text="t", chunk_ids=["p2"]),
            ]
        ),
        "verdict": Verdict(
            approved=False,
            issues=[ReviewIssue(claim_id="C2", issue_type=IssueType.OVERSTATED, feedback="x")],
            missing_facets=[],
            supported_claim_ids=["C1"],
        ),
        "revision_count": 2,
    }

    m = reflection_metrics(result)

    assert (m.claims, m.supported_claims, m.covered_facets) == (2, 1, 1)
    assert m.revisions_used == 2
    assert not m.release_ready


def test_metrics_for_a_refused_question():
    m = reflection_metrics({"facets": [], "draft": None, "verdict": None, "revision_count": 0})
    assert m.claims == 0 and not m.release_ready
