"""Tests for bugs found while testing the Streamlit UI against the real model."""

from datetime import datetime

from finsight.agents.reflection import ReflectionAgent
from finsight.graph import limitation_node, release_node
from finsight.kb.models import SourceVersion
from finsight.models import IssueType, ReviewIssue, Verdict

SOURCE = SourceVersion(
    version_id="v-test",
    url="https://www.canada.ca/chequing-accounts.html",
    title="Chequing accounts",
    fetched_at=datetime(2026, 12, 10, 9, 30),
    content_hash="abc",
    active=True,
)


def test_citations_get_source_link_and_snapshot_date(sample_evidence, sample_draft):
    state = {"draft": sample_draft, "evidence": sample_evidence}
    citations = release_node(state, SOURCE)["final_response"].citations

    assert citations
    for c in citations:
        assert c.source_url == SOURCE.url
        assert c.snapshot_date == "2026-12-10"
        assert c.heading_path


def test_out_of_scope_limitation_shows_planner_reason():
    reason = "The source does not contain current prices at named banks."
    state = {"draft": None, "verdict": None, "answerable": False, "scope_note": reason}
    limitations = limitation_node(state, SOURCE)["final_response"].limitations

    assert limitations == [reason]


def test_failed_review_names_missing_facets(sample_facets, sample_evidence, sample_draft):
    verdict = Verdict(
        approved=False,
        issues=[ReviewIssue(claim_id="C1", issue_type=IssueType.UNSUPPORTED, feedback="No.")],
        missing_facets=["F2", "F3"],
        supported_claim_ids=[],
    )
    state = {
        "draft": sample_draft,
        "verdict": verdict,
        "evidence": sample_evidence,
        "facets": sample_facets,
        "answerable": True,
        "scope_note": "This plan covers fees.",
    }
    fr = limitation_node(state, SOURCE)["final_response"]

    assert fr.answer_text == ""
    assert "could not produce" in fr.limitations[0]
    assert "This plan covers fees." not in fr.limitations
    assert "Transaction limits; Included services" in fr.limitations[-1]


class NeverCalled:
    def __init__(self, remaining):
        raise AssertionError("Reflection must not call the model when there is no draft")


def test_reflection_without_draft_does_not_crash():
    agent = ReflectionAgent(client_factory=NeverCalled)
    update = agent.run({"question": "q", "draft": None, "evidence": [], "model_calls": 4})

    assert update["verdict"].approved is False
    assert update["model_calls"] == 4
