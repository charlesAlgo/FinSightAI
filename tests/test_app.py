"""UI tests. They use the fake backend or a scripted model, so CI needs no GPU."""

import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from finsight.agents.retrieval import QueryRewrite, RelevanceFilter  # noqa: E402
from finsight.graph import run  # noqa: E402
from finsight.models import Draft, Plan, Verdict  # noqa: E402

APP_DIR = Path(__file__).resolve().parents[1] / "app"
APP = str(APP_DIR / "streamlit_app.py")
sys.path.insert(0, str(APP_DIR))


def ask(question: str) -> AppTest:
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.text_area[0].input(question)
    at.button[0].click().run()
    return at


def test_released_answer_shows_sources(monkeypatch):
    monkeypatch.setenv("FINSIGHT_FAKE", "1")
    at = ask("What should I compare between packages?")
    assert not at.exception
    headings = [s.value for s in at.subheader]
    assert "Answer" in headings and "Sources" in headings
    assert any("not financial advice" in i.value for i in at.info)


def test_limited_answer_is_a_warning_not_an_error(monkeypatch):
    monkeypatch.setenv("FINSIGHT_FAKE", "1")
    at = ask("Which bank stock should I buy?")
    assert not at.exception
    assert not at.error
    assert at.warning


def test_empty_question_does_not_run(monkeypatch):
    monkeypatch.setenv("FINSIGHT_FAKE", "1")
    at = ask("   ")
    assert [w.value for w in at.warning] == ["Please type a question first."]


class ScriptedModel:
    """Stands in for LLMClient: returns valid JSON for each schema."""

    def __init__(self, remaining: int):
        self.calls = 0

    def complete_json(self, system, user, schema):
        self.calls += 1
        ids = re.findall(r'"chunk_id":\s*"([^"]+)"', user)
        if schema is Plan:
            facet = {"facet_id": "F1", "description": "monthly fees", "answerable": True}
            return Plan(facets=[facet], answerable=True, scope_note="ok")
        if schema is QueryRewrite:
            return QueryRewrite(queries={"F1": ["monthly fee chequing account"]})
        if schema is RelevanceFilter:
            return RelevanceFilter(relevant_chunk_ids=ids)
        if schema is Draft:
            claim = {"claim_id": "C1", "facet_id": "F1", "text": "Fees vary.", "chunk_ids": ids[:1]}
            return Draft(claims=[claim])
        return Verdict(approved=True, issues=[], missing_facets=[], supported_claim_ids=["C1"])


def test_pipeline_wiring_builds_search_index(tmp_path):
    from backend import build_pipeline

    p = build_pipeline(tmp_path / "kb.sqlite", client_factory=ScriptedModel)
    assert p["retriever"].search.chunks, "search index is empty: rebuild() was not called"

    response = run(
        "What fees apply?",
        p["planner"],
        p["retriever"],
        p["writer"],
        p["reflector"],
        source=p["version"],
    )
    assert response.status == "released"
    assert response.citations
    assert all(c.source_url and c.snapshot_date for c in response.citations)
