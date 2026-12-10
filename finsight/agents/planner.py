import json
from pathlib import Path

from finsight.agents.base import BaseAgent, PlannerState, PlanUpdate
from finsight.llm.client import LLMClient, ModelFailure
from finsight.models import Plan

MAX_MODEL_CALLS = 12
PROMPT = (Path(__file__).resolve().parents[1] / "prompts" / "planner.md").read_text(
    encoding="utf-8"
)


class PlannerAgent(BaseAgent):
    def __init__(self, client_factory=LLMClient, max_model_calls: int = MAX_MODEL_CALLS):
        self.client_factory = client_factory
        self.max_model_calls = max_model_calls

    def run(self, state: PlannerState) -> PlanUpdate:
        calls = state["model_calls"]
        question = state["question"].strip()
        remaining = self.max_model_calls - calls
        if remaining <= 0:
            note = "The model-call budget was reached before planning."
        elif not question:
            note = "Enter a question about chequing accounts."
        else:
            client = self.client_factory(remaining)
            try:
                plan = client.complete_json(PROMPT, json.dumps({"question": question}), Plan)
            except ModelFailure as exc:
                note = str(exc)
            else:
                return PlanUpdate(
                    facets=plan.facets,
                    answerable=plan.answerable,
                    scope_note=plan.scope_note,
                    model_calls=calls + client.calls,
                )
            calls += client.calls
        return PlanUpdate(facets=[], answerable=False, scope_note=note, model_calls=calls)


def route_after_plan(state: PlanUpdate, max_model_calls: int = MAX_MODEL_CALLS) -> str:
    if state["model_calls"] >= max_model_calls:
        return "limitation"
    if state["answerable"] and state["facets"]:
        return "retrieve"
    return "limitation"
