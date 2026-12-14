"""Integration regressions using scripted agents, not a real LLM."""

from finsight.graph import run_detailed
from finsight.models import Claim, Draft, IssueType, ReviewIssue, Verdict


class Agent:
    def __init__(self, fn):
        self.fn = fn

    def run(self, state):
        return self.fn(state)


def test_case4_graph_recovers_and_cites_missing_passage(sample_facets, sample_evidence):
    first, missing = sample_evidence[:2]

    def retrieve(state):
        second = bool(state["verdict"])
        return {
            "evidence": [first, missing] if second else [first],
            "retrieval_count": int(second),
            "model_calls": state["model_calls"] + 2,
        }

    def write(state):
        claims = [
            Claim(claim_id=f"C{i}", facet_id=p.facet_id, text=p.text, chunk_ids=[p.chunk_id])
            for i, p in enumerate(state["evidence"], 1)
        ]
        return {
            "draft": Draft(claims=claims),
            "revision_count": int(state["draft"] is not None),
            "model_calls": state["model_calls"] + 1,
        }

    def review(state):
        recovered = len(state["evidence"]) == 2
        issues = (
            []
            if recovered
            else [
                ReviewIssue(
                    claim_id="C2", issue_type=IssueType.MISSING_EVIDENCE, feedback="Find F2"
                )
            ]
        )
        return {
            "verdict": Verdict(
                approved=recovered,
                issues=issues,
                missing_facets=[] if recovered else ["F2"],
                supported_claim_ids=["C1", "C2"] if recovered else ["C1"],
            ),
            "model_calls": state["model_calls"] + 1,
        }

    result = run_detailed(
        "Synthetic case 4",
        Agent(lambda _: {"facets": sample_facets[:2], "answerable": True, "model_calls": 1}),
        Agent(retrieve),
        Agent(write),
        Agent(review),
    )
    route = [entry.split(":", 1)[0] for entry in result["trace"]]
    assert route == [
        "plan",
        "retrieve",
        "write",
        "review",
        "retrieve",
        "write",
        "review",
        "release",
    ]
    assert result["retrieval_count"] == 1
    assert result["model_calls"] == 9
    assert missing.chunk_id in {c.chunk_id for c in result["final_response"].citations}


def test_case5_graph_stops_without_search():
    def unexpected(_):
        raise AssertionError("Out-of-scope questions must not reach another agent.")

    result = run_detailed(
        "Which bank stock should I buy?",
        Agent(
            lambda _: {
                "facets": [],
                "answerable": False,
                "scope_note": "Investment advice is out of scope.",
                "model_calls": 1,
            }
        ),
        Agent(unexpected),
        Agent(unexpected),
        Agent(unexpected),
    )
    assert result["final_response"].status == "limited"
    assert "out of scope" in result["final_response"].limitations[0]
    assert [s.split(":", 1)[0] for s in result["trace"]] == ["plan", "limitation"]
    assert result["model_calls"] == 1


def test_trace_in_fake_ui(monkeypatch):
    from pathlib import Path

    from streamlit.testing.v1 import AppTest

    app = Path(__file__).resolve().parents[1] / "app"
    monkeypatch.setenv("FINSIGHT_FAKE", "1")
    monkeypatch.syspath_prepend(str(app))
    at = AppTest.from_file(str(app / "streamlit_app.py")).run()
    at.text_area[0].input("Compare monthly fees")
    at.button[0].click().run()
    assert not at.exception
    assert any(e.label == "Run trace" for e in at.expander)
    assert any("Simulated backend" in m.value for m in at.markdown)
