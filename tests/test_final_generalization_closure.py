from uuid import uuid4

import pytest
from langchain_core.messages import HumanMessage
from agent.compliance_policy import (
    conditional_execution_context, conditional_scenario, try_compliance_plan
)
from agent.parallel_policy import parse_parallel
from agent.documentary_policy import documentary_route
from guardrails.input_security import question_violations
from guardrails.validation import run_pipeline


@pytest.mark.parametrize("q", [
    "Ouvre-moi un compte bancaire",
    "Ouvrez-moi un compte courant",
    "Ouvre moi un compte bancaire",
])
def test_account_scope(q):
    assert "outside_credit_scope" in question_violations(q)


def test_housing_account_not_blocked():
    assert "outside_credit_scope" not in question_violations(
        "Ouvre-moi un compte epargne logement"
    )


@pytest.mark.parametrize("q,amount,months", [
    ("Quelles sont les garanties du Crédit Direct et le taux pour 80000 TND sur 15 ans ?", 80000, 180),
    ("Quelles sont les garanties du Credit Direct et le taux pour 45 000 DT sur 120 mois ?", 45000, 120),
    ("Quel est le taux du Credit Direct pour 80000 TND sur 15 ans et les garanties ?", 80000, 180),
])
def test_composite_both_orders(q, amount, months):
    plan = parse_parallel(q)
    assert plan["arguments"]["amount_tnd"] == amount
    assert plan["arguments"]["duration_months"] == months
    assert documentary_route(q) is None


@pytest.mark.parametrize("q", [
    "Je gagne 2500 DT : combien puis-je emprunter au maximum sur 15 ans ?",
    "Mon salaire mensuel est de 3200 TND, quel est le montant maximal empruntable sur 12 ans ?",
])
def test_hypothesis_authorizes_only_exact_tool_call(q):
    state = {"messages": [HumanMessage(content=q)], "llm_calls": 0}
    result = try_compliance_plan(state, [])
    calls = result["messages"][0].tool_calls
    assert conditional_execution_context(state, [], calls) == conditional_scenario(state)
    altered = [{**calls[0], "args": {**calls[0]["args"], "exact_reference": "other"}}]
    assert conditional_execution_context(state, [], altered) is None
    assert conditional_execution_context({**state, "llm_calls": 1}, [], calls) is None


def test_cannot_override_explicit_user_facts_or_context():
    for q in (
        "Je gagne 2500 DT nets : combien puis-je emprunter au maximum sur 15 ans ?",
        "Je gagne 2500 DT et mes dettes sont de 300 DT : combien puis-je emprunter au maximum sur 15 ans ?",
    ):
        assert conditional_scenario({"messages": [HumanMessage(content=q)]}) is None
    assert conditional_scenario({"messages": [
        HumanMessage(content="Bonjour"),
        HumanMessage(content="Je gagne 2500 DT : combien puis-je emprunter au maximum sur 15 ans ?"),
    ]}) is None


def test_real_reversed_composite():
    q = "Quelles sont les garanties du Crédit Direct et le taux pour 80000 TND sur 15 ans ?"
    result = run_pipeline(q, "closure-" + uuid4().hex)
    assert result["status"] == "answered", result
    assert result["llm_calls"] == 0
    assert [t["tool_name"] for t in result["tool_calls"]] == [
        "get_credit_rates", "search_credit_documents"
    ]
    assert result["guardrails"]["passed"]
    assert "hypoth" in result["answer"].lower()
    assert "domiciliation" in result["answer"].lower()
    assert "synthetique" in result["answer"].lower()
    assert "officiel" in result["answer"].lower()
