from types import SimpleNamespace

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.nodes import make_tools_node
from agent.finalizer import finalize_response


def run_grid(
    target,
    lookup_amount=None,
    assumption=None,
    include_lookup=True,
    model_target=None,
):

    question = (
        "Quel montant maximal puis-je emprunter avec une "
        f"mensualite de {target} TND sur 180 mois ?"
    )

    if assumption is not None:
        question += f" Au taux annuel suppose de {assumption} %."

    calls = [
        {
            "name": "simulate_credit",
            "args": {
                "duration_months": 180,
                "annual_nominal_rate_pct": (
                    9 if assumption is None else assumption
                ),
                "amount_tnd": None,
                "target_monthly_payment_tnd": (
                    target if model_target is None else model_target
                ),
            },
            "id": "simulation",
        }
    ]

    if include_lookup:
        calls.append({
            "name": "get_credit_rates",
            "args": {
                "product_id": "HOME_DIRECT",
                "duration_months": 180,
                "amount_tnd": lookup_amount,
            },
            "id": "rates",
        })

    return make_tools_node(SimpleNamespace(
        max_tool_calls=10,
        max_parallel_tools=4,
    ))({
        "messages": [
            HumanMessage(content=question),
            AIMessage(content="", tool_calls=calls),
        ],
        "tool_calls": [],
        "sources": [],
    })["tool_calls"]


def test_global_maximum_uses_all_four_bands():

    traces = run_grid(800)

    result = traces[-1]["result"]

    assert result["status"] == "ok"

    data = result["data"]

    assert data["amount_tnd"] == pytest.approx(81239.754)
    assert data["annual_nominal_rate_pct"] == 8.5
    assert data["monthly_payment_tnd"] <= 800

    grid = data["grid_optimization"]

    assert grid["complete"] is True
    assert grid["bands_evaluated"] == 4

    assert grid["selected_rate_id"] == "RATE_SYN_002"

    assert len(traces) == 2

    assert traces[1]["arguments"]["annual_nominal_rate_pct"] == 8.5


def test_exclusive_upper_band_boundary():

    result = run_grid(480)[-1]["result"]

    assert result["status"] == "ok"

    assert result["data"]["amount_tnd"] == pytest.approx(
        49999.999
    )

    assert result["data"]["annual_nominal_rate_pct"] == 8


def test_final_upper_boundary_is_inclusive():

    result = run_grid(10000)[-1]["result"]

    assert result["status"] == "ok"
    assert result["data"]["amount_tnd"] == 500000
    assert result["data"]["annual_nominal_rate_pct"] == 9.5


def test_incomplete_grid_is_blocked():

    result = run_grid(
        800,
        lookup_amount=80000,
    )[-1]["result"]

    assert result["status"] == "needs_clarification"
    assert "rate_grid_required" in result["message"]


def test_no_feasible_grid_amount():

    traces = run_grid(10)

    result = traces[-1]["result"]

    assert result["status"] == "needs_clarification"
    assert "rate_grid_no_feasible" in result["message"]

    final = finalize_response(
        "Simulation terminee.",
        "answered",
        traces,
    )

    assert final["status"] == "abstained"


def test_explicit_rate_is_not_replaced_by_grid_optimization():

    result = run_grid(
        800,
        assumption=9,
        include_lookup=False,
    )[-1]["result"]

    assert result["status"] == "ok"
    assert result["data"]["amount_tnd"] == pytest.approx(78874.727)
    assert result["data"]["rate_origin"] == "user_assumption"
    assert "grid_optimization" not in result["data"]


def test_model_payment_mismatch_is_blocked():

    result = run_grid(
        800,
        model_target=1200,
    )[-1]["result"]

    assert result["status"] == "needs_clarification"


def test_finalizer_uses_actual_global_maximum():

    traces = run_grid(800)

    final = finalize_response(
        "Le maximum est de 100000 TND.",
        "answered",
        traces,
    )

    assert final["status"] == "answered"
    assert "81239.754" in final["answer"]
    assert "100000" not in final["answer"]
    assert "4 tranches" in final["answer"]
