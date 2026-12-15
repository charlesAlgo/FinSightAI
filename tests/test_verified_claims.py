"""Claims verified in one review stay verified while their text is unchanged.

Real-model runs showed the reviewer rejecting, in round 3, sentences it had verified in
rounds 1 and 2; the limitation then released nothing (docs/EVALUATION.md).
"""

import json
from unittest.mock import patch

from finsight.agents.reflection import ReflectionAgent, verified_claim_ids
from finsight.agents.writer import normalize_draft
from finsight.graph import limitation_node
from finsight.llm.client import LLMClient
from finsight.models import Claim, Draft, Facet, IssueType, Passage, ReviewIssue, Verdict


def passage(cid, facet):
    return Passage(
        chunk_id=cid,
        facet_id=facet,
        score=0.5,
        text=f"Source text {cid}.",
        heading_path="Heading",
        version_id="v1",
        position=1,
    )


def claim(cid, facet, source, text="Source text."):
    return Claim(claim_id=cid, facet_id=facet, text=text, chunk_ids=[source])


def state(draft, verdict=None, model_calls=4):
    return {
        "question": "q",
        "model_calls": model_calls,
        "answerable": True,
        "facets": [Facet(facet_id=f, description=f, answerable=True) for f in ("F1", "F2")],
        "evidence": [passage("p1", "F1"), passage("p2", "F2")],
        "draft": draft,
        "verdict": verdict,
    }


def verified(*ids, issues=()):
    return Verdict(
        approved=False, issues=list(issues), missing_facets=[], supported_claim_ids=list(ids)
    )


def test_verified_ids_exclude_claims_with_issues():
    issue = ReviewIssue(claim_id="C2", issue_type=IssueType.OVERSTATED, feedback="x")
    s = state(None, verified("C1", "C2", issues=[issue]))
    assert verified_claim_ids(s) == {"C1"}
    assert verified_claim_ids(state(None)) == set()


def test_verified_claims_survive_a_model_that_flips():
    draft = Draft(claims=[claim("C1", "F1", "p1"), claim("C2", "F2", "p2")])
    sent = []

    def chat(self, messages):
        sent.append(messages[-1]["content"])
        # The model wrongly rejects C1 as well; C1 must not be re-judged.
        return json.dumps(
            {
                "approved": True,
                "issues": [{"claim_id": "C1", "issue_type": "UNSUPPORTED", "feedback": "flip"}],
                "missing_facets": [],
                "supported_claim_ids": ["C2"],
            }
        )

    with patch.object(LLMClient, "chat", chat):
        result = ReflectionAgent().run(state(draft, verified("C1")))

    # The model sees every claim (same context as before), but cannot un-verify C1.
    claims_sent = [c["claim_id"] for c in json.loads(sent[0])["claims"]]
    assert claims_sent == ["C1", "C2"]
    assert result["verdict"].supported_claim_ids == ["C1", "C2"]
    assert result["verdict"].approved
    assert result["model_calls"] == 5


def test_no_model_call_when_every_claim_was_verified():
    draft = Draft(claims=[claim("C1", "F1", "p1"), claim("C2", "F2", "p2")])
    with patch.object(LLMClient, "chat", side_effect=AssertionError("no call expected")):
        result = ReflectionAgent().run(state(draft, verified("C1", "C2")))
    assert result["verdict"].approved
    assert result["verdict"].supported_claim_ids == ["C1", "C2"]
    assert result["model_calls"] == 4


def test_verified_claims_are_kept_when_the_model_call_fails():
    draft = Draft(claims=[claim("C1", "F1", "p1"), claim("C2", "F2", "p2")])
    with patch.object(LLMClient, "chat", return_value="not json"):
        result = ReflectionAgent().run(state(draft, verified("C1")))
    verdict = result["verdict"]
    assert verdict.supported_claim_ids == ["C1"]
    assert not verdict.approved
    # No issues, so the router ends the run in a limitation (one repair retry, then stop).
    assert verdict.issues == []


def test_verified_claims_are_kept_when_the_call_budget_is_spent():
    draft = Draft(claims=[claim("C1", "F1", "p1"), claim("C2", "F2", "p2")])
    with patch.object(LLMClient, "chat", side_effect=AssertionError("no call expected")):
        result = ReflectionAgent().run(state(draft, verified("C1"), model_calls=12))
    assert result["verdict"].supported_claim_ids == ["C1"]
    assert result["model_calls"] == 12


def test_writer_never_reuses_a_verified_claim_id():
    # C1 was verified, but its chunk left the evidence, so the Writer drops it.
    s = state(Draft(claims=[claim("C1", "F1", "gone")]), verified("C1"))
    new = Draft(claims=[claim("C1", "F1", "p1", text="A different sentence.")])
    result = normalize_draft(new, s)
    assert [c.claim_id for c in result.claims] == ["C1-new"]


def test_limitation_releases_claims_verified_in_an_earlier_round():
    draft = Draft(claims=[claim("C1", "F1", "p1"), claim("C3", "F2", "p2")])
    rejected = ReviewIssue(claim_id="C3", issue_type=IssueType.OVERSTATED, feedback="x")
    s = state(draft, verified("C1", issues=[rejected]))

    with patch.object(
        LLMClient,
        "chat",
        return_value=json.dumps(
            {
                "approved": False,
                "issues": [{"claim_id": "C3", "issue_type": "OVERSTATED", "feedback": "x"}],
                "missing_facets": [],
                "supported_claim_ids": [],
            }
        ),
    ):
        s["verdict"] = ReflectionAgent().run(s)["verdict"]

    response = limitation_node(s)["final_response"]
    assert response.answer_text == "Source text."
    assert [c.chunk_id for c in response.citations] == ["p1"]


def test_partial_answer_names_unanswered_facets_not_the_scope_note():
    omitted = ReviewIssue(claim_id="F2", issue_type=IssueType.UNSUPPORTED, feedback="omitted")
    s = state(Draft(claims=[claim("C1", "F1", "p1")]), verified("C1", issues=[omitted]))
    s["scope_note"] = "The plan compares fees."

    response = limitation_node(s)["final_response"]

    assert response.answer_text == "Source text."
    assert response.limitations == ["The reviewer could not verify an answer for: F2"]
