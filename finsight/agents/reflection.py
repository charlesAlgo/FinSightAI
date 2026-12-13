import json
from pathlib import Path

from finsight.agents.base import BaseAgent
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Verdict

PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "reflection.md").read_text(
    encoding="utf-8"
)


class ReflectionAgent(BaseAgent):
    def __init__(self, client_factory=LLMClient, max_model_calls: int = 12):
        self.client_factory = client_factory
        self.max_model_calls = max_model_calls

    def run(self, state: dict) -> dict:
        calls = state["model_calls"]

        remaining = self.max_model_calls - calls
        if remaining <= 0:
            return {
                "verdict": Verdict(
                    approved=False, issues=[], missing_facets=[], supported_claim_ids=[]
                ),
                "model_calls": self.max_model_calls,
            }

        draft = state.get("draft")
        if draft is None:
            # The Writer failed, so there is nothing to review. Do not call the model.
            return {
                "verdict": Verdict(
                    approved=False, issues=[], missing_facets=[], supported_claim_ids=[]
                ),
                "model_calls": calls,
            }

        client = self.client_factory(remaining)
        evidence_data = [
            {"chunk_id": p.chunk_id, "text": p.text, "facet_id": p.facet_id}
            for p in (state.get("evidence") or [])
        ]
        facet_data = [
            {"facet_id": f.facet_id, "description": f.description} for f in state.get("facets", [])
        ]
        claims_data = [
            {
                "claim_id": c.claim_id,
                "facet_id": c.facet_id,
                "text": c.text,
                "chunk_ids": c.chunk_ids,
            }
            for c in draft.claims
        ]
        user_msg = json.dumps(
            {
                "question": state["question"],
                "facets": facet_data,
                "evidence": evidence_data,
                "claims": claims_data,
                "gaps": draft.gaps,
            }
        )

        try:
            verdict = client.complete_json(PROMPT, user_msg, Verdict)
        except ModelFailure:
            return {
                "verdict": Verdict(
                    approved=False, issues=[], missing_facets=[], supported_claim_ids=[]
                ),
                "model_calls": calls + client.calls,
            }

        return {
            "verdict": verdict,
            "model_calls": calls + client.calls,
        }
