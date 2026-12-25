from types import SimpleNamespace

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.nodes import make_tools_node
from agent.finalizer import finalize_response
from tools.registry import execute_tool


def sim(rate=8.5, amount=80000, target=None):
    return {
        "name": "simulate_credit",
        "args": {
            "duration_months": 180,
            "annual_nominal_rate_pct": rate,
            "amount_tnd": amount,
            "target_monthly_payment_tnd": target,
        },
        "id": "sim",
    }


def rates(amount=80000):
    return {
        "name": "get_credit_rates",
        "args": {
            "product_id": "HOME_DIRECT",
            "duration_months": 180,
            "amount_tnd": amount,
        },
        "id": "rates",
    }


def run_node(question, calls, previous=None):
    settings = SimpleNamespace(
        max_tool_calls=10,
        max_parallel_tools=4,
    )

    return make_tools_node(settings)({
        "messages": [
            HumanMessage(content=question),
            AIMessage(content="", tool_calls=calls),
        ],
        "tool_calls": previous or [],
        "sources": [],
    })["tool_calls"]


def test_explicit_annual_assumption_is_allowed():
    traces = run_node(
        "Simule 80000 TND au taux annuel suppose de 9 %",
        [sim(rate=9)],
    )

    result = traces[-1]["result"]

    assert result["status"] == "ok"
    assert result["data"]["rate_origin"] == "user_assumption"


def test_mismatched_explicit_rate_is_blocked():
    traces = run_node(
        "Simule 80000 TND au taux annuel suppose de 9 %",
        [sim(rate=8.5)],
    )

    assert traces[-1]["result"]["status"] == "needs_clarification"


def test_unverified_rate_is_blocked():
    traces = run_node(
        "Simule le credit direct de 80000 TND",
        [sim()],
    )

    assert traces[-1]["result"]["status"] == "needs_clarification"

    final = finalize_response(
        "Simulation terminee.",
        "answered",
        traces,
    )

    assert final["status"] == "needs_clarification"


def test_rate_lookup_runs_before_simulation():
    traces = run_node(
        "Simule le credit direct de 80000 TND",
        [sim(), rates()],
    )

    assert [trace["tool_name"] for trace in traces] == [
        "get_credit_rates",
        "simulate_credit",
    ]

    result = traces[-1]["result"]

    assert result["status"] == "ok"
    assert result["data"]["rate_origin"] == "synthetic_rate_grid"
    assert result["data"]["rate_references"] == ["RATE_SYN_002"]


def test_wrong_rate_after_lookup_is_blocked():
    traces = run_node(
        "Simule le credit direct de 80000 TND",
        [sim(rate=9), rates()],
    )

    assert traces[-1]["result"]["status"] == "needs_clarification"


@pytest.mark.parametrize(
    "rate, expected",
    [(8.5, "needs_clarification"), (9, "ok")],
)
def test_exact_rate_band_boundary(rate, expected):
    traces = run_node(
        "Simule le credit direct de 100000 TND",
        [
            rates(),
            sim(rate=rate, amount=100000),
        ],
    )

    # A lookup for 80000 is not enough to authorize a new band.
    assert traces[-1]["result"]["status"] == "needs_clarification"

    traces = run_node(
        "Simule le credit direct de 100000 TND",
        [
            rates(amount=100000),
            sim(rate=rate, amount=100000),
        ],
    )

    assert traces[-1]["result"]["status"] == expected


@pytest.mark.parametrize(
    "rate, expected",
    [(8.5, "ok"), (9, "needs_clarification")],
)
def test_inverse_result_must_match_rate_band(rate, expected):
    traces = run_node(
        "Simule un credit direct avec une mensualite de 800 TND",
        [
            rates(amount=None),
            sim(rate=rate, amount=None, target=800),
        ],
    )

    assert traces[-1]["result"]["status"] == expected


def test_savings_plan_documented_normal_rate():

    plans_result = execute_tool("get_savings_plans", {})

    assert plans_result["status"] == "ok"

    plan = plans_result["data"]["plans"][0]

    traces = run_node(
        "Simule le credit normal du PEL",
        [
            sim(
                rate=plan["normal_annual_rate_pct"],
                amount=plan["normal_credit_tnd"],
            ),
            {
                "name": "get_savings_plans",
                "args": {},
                "id": "pel",
            },
        ],
    )

    result = traces[-1]["result"]

    assert result["status"] == "ok"
    assert result["data"]["rate_origin"] == "documented_savings_plan"


def test_assumption_disclosure_in_final_answer():
    traces = run_node(
        "Simule 80000 TND au taux suppose de 9 %",
        [sim(rate=9)],
    )

    final = finalize_response(
        "Simulation terminee.",
        "answered",
        traces,
    )

    assert final["status"] == "answered"
    assert "non un taux bancaire officiel" in final["answer"]
