import json
from pathlib import Path

from finsight.agents.base import BaseAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Draft, Verdict

PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "writer.md").read_text(encoding="utf-8")


def _build_feedback(verdict: Verdict) -> str:
    lines = ["Reviewer feedback:"]
    for issue in verdict.issues:
        lines.append(f"- {issue.claim_id}: [{issue.issue_type.value}] {issue.feedback}")
    if verdict.missing_facets:
        lines.append(f"- Missing facets: {', '.join(verdict.missing_facets)}")
    return "\n".join(lines)


class WriterAgent(BaseAgent):
    def __init__(self, client_factory=LLMClient, max_model_calls: int = 12):
        self.client_factory = client_factory
        self.max_model_calls = max_model_calls

    def run(self, state: dict) -> dict:
        calls = state["model_calls"]
        revision_count = state.get("revision_count", 0)
        is_revision = state.get("draft") is not None

        remaining = self.max_model_calls - calls
        if remaining <= 0:
            return {"draft": state.get("draft"), "model_calls": self.max_model_calls}

        client = self.client_factory(remaining)

        evidence_data = [
            {"chunk_id": p.chunk_id, "text": p.text, "facet_id": p.facet_id}
            for p in (state.get("evidence") or [])
        ]
        facet_data = [
            {"facet_id": f.facet_id, "description": f.description} for f in state.get("facets", [])
        ]
        user_msg = json.dumps(
            {
                "question": state["question"],
                "facets": facet_data,
                "evidence": evidence_data,
            }
        )

        verdict = state.get("verdict")
        if verdict is not None and verdict.issues:
            user_msg += "\n\n" + _build_feedback(verdict)

        try:
            draft = client.complete_json(PROMPT, user_msg, Draft)
        except ModelFailure:
            return {
                "draft": state.get("draft"),
                "revision_count": revision_count,
                "model_calls": calls + client.calls,
            }

        return {
            "draft": draft,
            "revision_count": revision_count + (1 if is_revision else 0),
            "model_calls": calls + client.calls,
        }
