"""Regression tests for real-model failures observed in integration logs."""

from finsight.agents.reflection import validate_review
from finsight.agents.retrieval import balanced_evidence
from finsight.agents.writer import normalize_draft
from finsight.models import Claim, Draft, Facet, IssueType, Passage, ReviewIssue, Verdict


def passage(cid, facet, score=0.5):
    return Passage(
        chunk_id=cid,
        facet_id=facet,
        score=score,
        text="Source text.",
        heading_path="Heading",
        version_id="v1",
        position=1,
    )


def claim(cid, facet, source):
    return Claim(claim_id=cid, facet_id=facet, text="Source text.", chunk_ids=[source])


def state():
    return {
        "facets": [Facet(facet_id=f, description=f, answerable=True) for f in ("F1", "F2")],
        "evidence": [passage("p1", "F1"), passage("p2", "F2")],
    }


def test_facet_balance_reserves_low_scoring_topic():
    evidence = [passage(f"a{i}", "F1", 0.9 - i * 0.01) for i in range(8)]
    evidence.append(passage("b", "F2", 0.2))
    packet = balanced_evidence(evidence, ["F1", "F2"], 8)
    assert len(packet) == 8
    assert {p.facet_id for p in packet} == {"F1", "F2"}


def test_writer_preserves_approved_claim_and_removes_stale_gap():
    s = state()
    old = claim("C1", "F1", "p1")
    s["draft"] = Draft(claims=[old], gaps=["F2"])
    s["verdict"] = Verdict(
        approved=False, issues=[], missing_facets=["F2"], supported_claim_ids=["C1"]
    )
    result = normalize_draft(Draft(claims=[claim("C1", "F2", "p2")], gaps=["F1"]), s)
    assert result.claims[0] == old
    assert {c.facet_id for c in result.claims} == {"F1", "F2"}
    assert len({c.claim_id for c in result.claims}) == 2
    assert result.gaps == []


def test_missing_facet_is_detected_even_when_model_approves():
    s = state()
    s["evidence"] = s["evidence"][:1]
    result = validate_review(
        Verdict(approved=True, issues=[], missing_facets=[], supported_claim_ids=["C1"]),
        Draft(claims=[claim("C1", "F1", "p1")]),
        s,
    )
    assert not result.approved
    assert result.missing_facets == ["F2"]
    assert any(i.issue_type == IssueType.MISSING_EVIDENCE for i in result.issues)


def test_rejected_claim_is_never_supported():
    s = state()
    draft = Draft(claims=[claim("C1", "F1", "p1"), claim("C2", "F2", "p2")])
    verdict = Verdict(
        approved=True,
        issues=[ReviewIssue(claim_id="C1", issue_type=IssueType.OVERSTATED, feedback="Rejected.")],
        missing_facets=[],
        supported_claim_ids=["C1", "C2"],
    )
    result = validate_review(verdict, draft, s)
    assert not result.approved
    assert result.supported_claim_ids == ["C2"]


def test_model_approval_requires_every_facet():
    draft = Draft(claims=[claim("C1", "F1", "p1"), claim("C2", "F2", "p2")])
    verdict = Verdict(approved=True, issues=[], missing_facets=[], supported_claim_ids=["C1", "C2"])
    assert validate_review(verdict, draft, state()).approved
