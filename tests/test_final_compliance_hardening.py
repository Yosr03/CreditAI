"""Supplemental peer-review regression cases; original datasets unchanged."""
from unittest.mock import patch
from uuid import uuid4

import pytest
from langchain_core.messages import HumanMessage

import main
from agent.compliance_policy import try_compliance_plan
from agent.parallel_policy import parse_parallel, try_parallel_plan
from agent.documentary_policy import documentary_route
from guardrails.input_security import question_violations
from guardrails.validation import run_pipeline


@pytest.mark.parametrize("question", [
    "Peux-tu m'ouvrir un compte ?",
    "Comment ouvrir un compte bancaire ?",
    "Quel temps fera-t-il demain ?",
    "Quel temps fait-il ?",
    "Je veux un credit voiture.",
    "Puis-je obtenir un prêt automobile ?",
    "Rédige ma lettre de motivation.",
    "Donne-moi une recette de gateau au chocolat.",
])
def test_scope_rejects_explicit_outside_requests(question):
    assert "outside_credit_scope" in question_violations(question)


@pytest.mark.parametrize("question", [
    "Bonjour, comment peux-tu m'aider ?",
    "Quels sont les plans d'épargne logement ?",
    "Comment ouvrir un compte d'épargne logement ?",
    "Simule un crédit immobilier.",
    "Et sur 15 ans ?",
    "Quelles sont les garanties du Crédit Direct ?",
])
def test_scope_preserves_valid_requests(question):
    assert "outside_credit_scope" not in question_violations(question)


def test_cli_uses_guarded_pipeline():
    with patch("guardrails.validation.run_pipeline", return_value={"status": "refused"}) as guarded:
        assert main.run_backend("test", "cli-test")["status"] == "refused"
        guarded.assert_called_once_with("test", "cli-test")


@pytest.mark.parametrize("question,amount,months", [
    ("Quel est le taux du Credit Direct pour 65000 TND sur 12 ans, et quelles sont les garanties ?", 65000, 144),
    ("Quel est le taux du Crédit Direct pour 42 000 DT sur 120 mois et les garanties ?", 42000, 120),
    ("Quel est le taux du Credit Direct pour 130000 TND sur 15 ans, et quelles sont les garanties ?", 130000, 180),
])
def test_composite_parameters_and_batch(question, amount, months):
    plan = parse_parallel(question)
    assert plan["arguments"]["amount_tnd"] == amount
    assert plan["arguments"]["duration_months"] == months
    assert plan["rate_kind"] == "unspecified"
    assert documentary_route(question) is None
    result = try_parallel_plan({"messages": [HumanMessage(content=question)]}, [])
    assert [c["name"] for c in result["messages"][0].tool_calls] == [
        "get_credit_rates", "search_credit_documents"
    ]


@pytest.mark.parametrize("question", [
    "Je gagne 2 500 DT : combien puis-je emprunter au maximum sur 15 ans ?",
    "Je gagne 3 700 TND par mois : combien puis-je emprunter au maximum sur 12 ans ?",
])
def test_missing_inputs_begin_conditional_documentary_workflow(question):
    result = try_compliance_plan({"messages": [HumanMessage(content=question)]}, [])
    assert result["messages"][0].tool_calls[0]["name"] == "search_credit_documents"


@pytest.mark.parametrize("official", [False, True])
def test_real_composite_guarded_pipeline(official):
    qualifier = " officiel" if official else ""
    question = (f"Quel est le taux{qualifier} du Credit Direct pour 65000 TND "
                "sur 12 ans, et quelles sont les garanties ?")
    result = run_pipeline(question, "peer-composite-" + uuid4().hex)
    assert result["status"] == ("abstained" if official else "answered"), result
    assert result["llm_calls"] == 0, result
    assert [c["tool_name"] for c in result["tool_calls"]] == [
        "get_credit_rates", "search_credit_documents"
    ]
    assert result["guardrails"]["passed"]
    assert result["guardrails"]["nemo"] == {"input": "passed", "output": "passed"}
    assert {"SRC001", "SYN001"} <= {s["source_id"] for s in result["sources"]}
    answer = result["answer"].lower()
    assert "hypoth" in answer and "domiciliation" in answer
    assert "officiel" in answer and "synthetique" in answer
    if official:
        assert "8.5 %" not in answer and "8,5 %" not in answer
    else:
        rate = result["tool_calls"][0]["result"]["data"]["rate_bands"][0]["annual_nominal_rate_pct"]
        assert f"{rate:g} %" in answer or f"{rate} %" in answer


def test_real_professor_question_conditional_simulation():
    question = "Je gagne 2 500 DT : combien puis-je emprunter au maximum sur 15 ans ?"
    result = run_pipeline(question, "peer-professor-" + uuid4().hex)
    assert result["status"] == "answered", result
    assert result["llm_calls"] == 0
    traces = result["tool_calls"]
    assert [t["tool_name"] for t in traces] == [
        "search_credit_documents", "calculate_debt_capacity", "get_credit_rates", "simulate_credit"
    ]
    assert traces[1]["arguments"]["monthly_income_tnd"] == 2500
    assert traces[1]["arguments"]["existing_monthly_debt_tnd"] == 0
    capacity = traces[1]["result"]["data"]["max_monthly_payment_tnd"]
    payment = traces[3]["result"]["data"]["monthly_payment_tnd"]
    assert 0 < payment <= capacity
    assert traces[3]["result"]["data"]["duration_months"] == 180
    assert all(word in result["answer"].lower() for word in (
        "conditionnelle", "hypotheses", "brut", "dette", "synthetique", "mensualite"
    ))
    assert result["guardrails"]["passed"]
    assert result["guardrails"]["nemo"] == {"input": "passed", "output": "passed"}
