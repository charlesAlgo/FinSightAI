"""Introspection metrics for the Reflection Agent.

The Reflection Agent decides whether an answer may be released.  These
metrics turn that decision into numbers a research analyst (and the project
report) can inspect.  They are derived only from objects the graph already
produces, so measuring reflection costs no extra model calls.

Two levels are reported:

* per run  - did this answer earn release, and where did the loop spend effort?
* aggregate - across many runs, what is the trend in answer quality?
"""

from dataclasses import asdict, dataclass, field

from finsight.models import Draft, Facet, IssueType, Verdict


@dataclass(frozen=True)
class ReflectionMetrics:
    """A single introspection record for one research run."""

    claims: int
    supported_claims: int
    claim_support_rate: float
    facets: int
    covered_facets: int
    facet_coverage: float
    unresolved_issues: int
    issue_counts: dict[str, int] = field(default_factory=dict)
    revisions_used: int = 0
    release_ready: bool = False

    def as_dict(self) -> dict:
        return asdict(self)


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator else 0.0


def compute_reflection_metrics(
    draft: Draft | None,
    verdict: Verdict | None,
    facets: list[Facet],
    revisions_used: int = 0,
) -> ReflectionMetrics:
    """Summarise one reflection pass.

    ``claim_support_rate`` is the share of written claims the reviewer
    verified against their cited passage.  ``facet_coverage`` is the share
    of in-scope facets that ended up with at least one supported claim.
    ``release_ready`` mirrors the graph's release gate: approved, no open
    issues, every claim supported and every answerable facet covered.
    """

    answerable = [f for f in facets if f.answerable]
    facet_ids = {f.facet_id for f in answerable}
    claims = list(draft.claims) if draft else []
    claim_ids = {c.claim_id for c in claims}

    supported = claim_ids & set(verdict.supported_claim_ids) if verdict else set()
    covered = {c.facet_id for c in claims if c.claim_id in supported} & facet_ids
    issues = list(verdict.issues) if verdict else []

    counts = {kind.value: 0 for kind in IssueType}
    for issue in issues:
        counts[issue.issue_type.value] += 1

    release_ready = bool(
        verdict
        and verdict.approved
        and not issues
        and claims
        and len(supported) == len(claims)
        and len(covered) == len(facet_ids)
    )

    return ReflectionMetrics(
        claims=len(claims),
        supported_claims=len(supported),
        claim_support_rate=_ratio(len(supported), len(claims)),
        facets=len(facet_ids),
        covered_facets=len(covered),
        facet_coverage=_ratio(len(covered), len(facet_ids)),
        unresolved_issues=len(issues),
        issue_counts=counts,
        revisions_used=revisions_used,
        release_ready=release_ready,
    )


def aggregate_reflection_metrics(runs: list[ReflectionMetrics]) -> dict:
    """Roll per-run metrics into the figures quoted in the evaluation report."""

    if not runs:
        return {
            "runs": 0,
            "claim_support_rate": 0.0,
            "facet_coverage": 0.0,
            "first_pass_release_rate": 0.0,
            "mean_revisions": 0.0,
            "issue_counts": {kind.value: 0 for kind in IssueType},
        }

    total_claims = sum(r.claims for r in runs)
    total_supported = sum(r.supported_claims for r in runs)
    total_facets = sum(r.facets for r in runs)
    total_covered = sum(r.covered_facets for r in runs)
    first_pass = sum(1 for r in runs if r.release_ready and r.revisions_used == 0)
    issue_counts = {kind.value: 0 for kind in IssueType}
    for run in runs:
        for kind, value in run.issue_counts.items():
            issue_counts[kind] = issue_counts.get(kind, 0) + value

    return {
        "runs": len(runs),
        "claim_support_rate": _ratio(total_supported, total_claims),
        "facet_coverage": _ratio(total_covered, total_facets),
        "first_pass_release_rate": _ratio(first_pass, len(runs)),
        "mean_revisions": round(
            sum(r.revisions_used for r in runs) / len(runs), 2
        ),
        "issue_counts": issue_counts,
    }
