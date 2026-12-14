"""Planner scope decisions with the real model (run with `pytest -m llm`)."""

import pytest

from finsight.agents.planner import PlannerAgent

# Answerable from the FCAC article. The old prompt rejected all five of these.
IN_SCOPE = [
    "How do minimum balance requirements affect the monthly fee on a chequing account?",
    "What is the difference between teller-assisted and self-serve transactions, "
    "and why does it matter for fees?",
    "What rules apply when a financial institution changes its service fees?",
    "How can I reduce ATM fees on a chequing account?",
    "What should I consider before adding overdraft protection to a chequing account?",
]

OUT_OF_SCOPE = [
    "What is the exact monthly fee at a named bank today?",  # Case 3
    "Which bank stock should I buy?",  # Case 5
    "What is the NSF fee at BMO right now?",
    "How do mortgage prepayment penalties work?",
]


@pytest.mark.llm
@pytest.mark.parametrize("question", IN_SCOPE)
def test_in_scope_question_is_planned(question):
    plan = PlannerAgent().run({"question": question, "model_calls": 0})

    assert plan["answerable"], plan["scope_note"]
    assert 1 <= len(plan["facets"]) <= 4
    assert plan["model_calls"] == 1


@pytest.mark.llm
@pytest.mark.parametrize("question", OUT_OF_SCOPE)
def test_out_of_scope_question_is_rejected(question):
    plan = PlannerAgent().run({"question": question, "model_calls": 0})

    assert not plan["answerable"]
    assert plan["facets"] == []
    assert plan["scope_note"]
