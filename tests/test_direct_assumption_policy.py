from copy import deepcopy
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from langchain_core.messages import HumanMessage, AIMessage

from agent.direct_assumption_policy import (
    request_match, try_direct_assumption_plan, try_direct_assumption_finalization,
)
from agent.graph import build_graph
from agent.settings import AgentSettings
from agent.nodes import make_tools_node
from guardrails.validation import run_pipeline

QUESTION = "Simule un crédit de 80 000 TND sur 180 mois avec un taux supposé de 9 %"


@pytest.mark.parametrize("question,amount,duration,rate", [
    (QUESTION, 80000, 180, 9),
    ("Simulez un prêt de 60 000 TND sur 120 mois au taux hypothétique de 8,5 %.", 60000, 120, 8.5),
    ("Simule un crédit de 10 000 TND sur 24 mois au taux supposé de 0 %.", 10000, 24, 0),
])
def test_direct_parameters(question, amount, duration, rate):
    state = {"messages": [HumanMessage(content=question)], "llm_calls": 0}
    plan = try_direct_assumption_plan(state, [])
    assert plan["messages"][0].tool_calls[0]["name"] == "simulate_credit"
    assert plan["messages"][0].tool_calls[0]["args"] == {
        "amount_tnd": amount, "duration_months": duration, "annual_nominal_rate_pct": rate,
    }
    assert plan["llm_calls"] == 0


@pytest.mark.parametrize("question", [
    QUESTION + " et indique aussi les garanties.",
    "Simule un crédit de 80 000 TND sur 180 mois au taux officiel.",
    "Simule un crédit de 80 000 TND au taux supposé de 9 %.",
    "Simule un crédit de 80 000 TND sur 180 mois au taux mensuel supposé de 9 %.",
    "Simule un crédit de 80 000 TND sur 180 mois au taux annuel supposé de 9 %.",
    "Et sur 180 mois ?",
])
def test_other_workflows_unchanged(question):
    assert request_match(question) is None


@pytest.mark.parametrize("question", [
    "Simule un crédit de 0 TND sur 180 mois au taux supposé de 9 %.",
    "Simule un crédit de 80 000 TND sur 0 mois au taux supposé de 9 %.",
    "Simule un crédit de 80,0001 TND sur 180 mois au taux supposé de 9 %.",
])
def test_invalid_input_clarifies(question):
    result = try_direct_assumption_plan({"messages": [HumanMessage(content=question)]}, [])
    assert result["status"] == "needs_clarification"
    assert not result["messages"][0].tool_calls


def actual_traces():
    state = {"messages": [HumanMessage(content=QUESTION)], "tool_calls": [], "sources": [],
             "llm_calls": 0}
    planned = try_direct_assumption_plan(state, [])
    updates = make_tools_node(AgentSettings())({
        **state, "messages": state["messages"] + planned["messages"],
    })
    return state, updates["tool_calls"]


@pytest.mark.parametrize("defect", ["amount", "rate", "origin", "status", "payment"])
def test_unverified_result_is_not_returned(defect):
    state, traces = actual_traces()
    traces = deepcopy(traces)
    if defect == "amount":
        traces[0]["arguments"]["amount_tnd"] = 90000
    elif defect == "rate":
        traces[0]["result"]["data"]["annual_nominal_rate_pct"] = 8
    elif defect == "origin":
        traces[0]["result"]["data"].pop("rate_origin")
    elif defect == "payment":
        traces[0]["result"]["data"]["monthly_payment_tnd"] = float("nan")
    else:
        traces[0]["result"]["status"] = "error"
    result = try_direct_assumption_finalization(state, traces)
    assert result["status"] in {"error", "abstained"}
    assert "811,413" not in result["answer"]


@pytest.mark.parametrize("previous_turn", [False, True])
def test_real_pipeline_no_llm_and_both_nemo_rails(previous_turn):
    model, classifier = Mock(), Mock()
    settings = AgentSettings()
    graph = build_graph(settings=settings, model=model, classifier=classifier)
    thread = "direct-" + uuid4().hex
    with patch("agent.runner.get_runtime", return_value=(settings, graph)):
        if previous_turn:
            assert run_pipeline("Bonjour", thread)["status"] == "answered"
        result = run_pipeline(QUESTION, thread)
    assert result["status"] == "answered", result
    assert result["llm_calls"] == 0
    assert len(result["tool_calls"]) == 1
    assert result["tool_calls"][0]["tool_name"] == "simulate_credit"
    assert result["sources"][0]["source_id"] == "CALC_SIM_001"
    assert "811,413 TND" in result["answer"]
    assert "interprété comme un taux annuel nominal" in result["answer"]
    assert result["guardrails"]["passed"] is True
    assert result["guardrails"]["nemo"] == {"input": "passed", "output": "passed"}
    model.invoke.assert_not_called()
    classifier.invoke.assert_not_called()
