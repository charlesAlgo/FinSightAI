import json
import unittest
from unittest.mock import patch

from finsight.agents.planner import PROMPT, PlannerAgent, route_after_plan
from finsight.llm.client import LLMClient, ModelFailure

COMPARE = "What should I compare between a fixed monthly package and pay-per-transaction?"
DESCRIPTIONS = ["Expected transaction volume", "Included services", "Excess charges"]
ACCEPT = {
    "answerable": True,
    "scope_note": "General chequing account fee structures.",
    "facets": [
        {"facet_id": f"F{i}", "description": text, "answerable": True}
        for i, text in enumerate(DESCRIPTIONS, 1)
    ],
}


class PlannerTests(unittest.TestCase):
    def plan(self, question, responses, used=0):
        with patch.object(LLMClient, "chat", side_effect=responses) as chat:
            state = {"question": question, "model_calls": used}
            result = PlannerAgent().run(state)
            self.assertEqual(state, {"question": question, "model_calls": used})
            self.assertEqual(result["model_calls"], used + chat.call_count)
            self.assertEqual(set(result), {"facets", "answerable", "scope_note", "model_calls"})
            if chat.called:
                messages = chat.call_args.args[0]
                self.assertIn(PROMPT, messages[0]["content"])
                self.assertEqual(json.loads(messages[1]["content"])["question"], question)
        return result

    def test_fee_comparison(self):
        plan = self.plan(COMPARE, [json.dumps(ACCEPT)])
        self.assertEqual([f.description for f in plan["facets"]], DESCRIPTIONS)
        self.assertEqual(route_after_plan(plan), "retrieve")

    def test_rejections(self):
        for question, reason in [
            (
                "What is the exact monthly fee at a named bank today?",
                "A dated snapshot lacks live prices.",
            ),
            (
                "Which bank stock should I buy?",
                "Personal investment advice is outside the article.",
            ),
        ]:
            with self.subTest(question=question):
                rejection = dict(answerable=False, facets=[], scope_note=reason)
                plan = self.plan(question, [json.dumps(rejection)])
                self.assertEqual(route_after_plan(plan), "limitation")
                self.assertEqual(plan["scope_note"], reason)

    def test_repair(self):
        plan = self.plan(COMPARE, ["bad json", json.dumps(ACCEPT)], used=2)
        self.assertEqual(plan["model_calls"], 4)
        self.assertTrue(plan["answerable"])

    def test_bad_schemas(self):
        facets = ACCEPT["facets"]
        for invalid in [[], facets * 2, [facets[0]] * 2, [dict(facets[0], answerable=False)]]:
            with self.subTest(invalid=invalid):
                bad = json.dumps(dict(ACCEPT, facets=invalid))
                plan = self.plan(COMPARE, [bad, bad])
                self.assertEqual(plan["model_calls"], 2)
                self.assertEqual(route_after_plan(plan), "limitation")

    def test_budget(self):
        for used, replies in [(12, []), (11, ["broken"]), (11, [json.dumps(ACCEPT)])]:
            with self.subTest(used=used, replies=replies):
                plan = self.plan(COMPARE, replies, used)
                self.assertEqual(plan["model_calls"], 12)
                self.assertEqual(route_after_plan(plan), "limitation")

    def test_blank(self):
        self.assertEqual(route_after_plan(self.plan(" ", [])), "limitation")

    def test_unavailable_model(self):
        plan = self.plan(COMPARE, [ModelFailure("Local model unavailable.")])
        self.assertEqual(plan["scope_note"], "Local model unavailable.")
        self.assertEqual(route_after_plan(plan), "limitation")
