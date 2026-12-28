from copy import deepcopy
from unittest.mock import Mock, patch
from uuid import uuid4
import pytest
from langchain_core.messages import HumanMessage

from agent.synthetic_direct_policy import (
    parameters, try_synthetic_direct_plan, try_synthetic_direct_finalization,
)
from agent.graph import build_graph
from agent.settings import AgentSettings
from guardrails.validation import run_pipeline
from tools.registry import execute_tool

Q = "Simule un Credit Direct de 65000 TND sur 144 mois avec le taux de la grille synthetique pedagogique."


@pytest.mark.parametrize("q", [
    Q + " Et indique les garanties.",
    "Quel est le taux synthetique du Credit Direct de 65000 TND sur 144 mois ?",
    "Simule un Credit Direct de 65000 TND sur 144 mois au taux officiel.",
    "Simule un Credit Direct de 65000 TND sur 144 mois au taux annuel suppose de 8 %.",
    "Et sur 144 mois ?",
    "Simule un Credit Direct de 0 TND sur 144 mois avec le taux de la grille synthetique.",
])
def test_does_not_intercept_other_requests(q):
    assert parameters({"messages": [HumanMessage(content=q)]}) is None


def test_rejects_unverified_rate_trace():
    state = {"messages": [HumanMessage(content=Q)], "llm_calls": 0}
    plan = try_synthetic_direct_plan(state, [])
    tool = plan["messages"][0].tool_calls[0]
    args = tool["args"]
    result = execute_tool("get_credit_rates", args)
    assert result["status"] == "ok"
    trace = {"tool_name": "get_credit_rates", "arguments": args, "result": result}
    correct = try_synthetic_direct_plan(state, [trace])
    assert correct["messages"][0].tool_calls[0]["name"] == "simulate_credit"
    bad = deepcopy(trace)
    bad["result"]["data"]["rate_bands"][0]["is_synthetic"] = False
    rejected = try_synthetic_direct_plan(state, [bad])
    assert rejected["status"] == "abstained"
    assert not rejected["messages"][0].tool_calls
    assert try_synthetic_direct_finalization(state, [bad])["status"] == "abstained"


@pytest.mark.parametrize("question,amount,duration", [
    (Q, 65000, 144),
    ("Simulez un Credit Direct de 35 000 DT sur 10 ans en utilisant la grille de taux synthetiques pedagogiques.", 35000, 120),
    ("Simule un Credit Direct de 125000 TND sur 180 mois au taux de la grille synthetique.", 125000, 180),
])
def test_guarded_pipeline_uses_both_real_tools(question, amount, duration):
    model, classifier = Mock(), Mock()
    settings = AgentSettings()
    graph = build_graph(settings=settings, model=model, classifier=classifier)
    with patch("agent.runner.get_runtime", return_value=(settings, graph)):
        result = run_pipeline(question, "synthetic-direct-" + uuid4().hex)
    assert result["status"] == "answered", result
    assert result["llm_calls"] == 0
    traces = result["tool_calls"]
    assert [t["tool_name"] for t in traces] == ["get_credit_rates", "simulate_credit"]
    rate = traces[0]["result"]["data"]["rate_bands"][0]["annual_nominal_rate_pct"]
    data = traces[1]["result"]["data"]
    assert data["amount_tnd"] == amount
    assert data["duration_months"] == duration
    assert data["annual_nominal_rate_pct"] == rate
    assert data["rate_origin"] == "synthetic_rate_grid"
    r = rate / 1200
    payment = amount*r/(1-(1+r)**(-duration)) if r else amount/duration
    assert data["monthly_payment_tnd"] == pytest.approx(payment, abs=.001)
    assert "synthetique" in result["answer"].lower()
    assert result["guardrails"]["nemo"] == {"input": "passed", "output": "passed"}
    model.invoke.assert_not_called()
    classifier.invoke.assert_not_called()
