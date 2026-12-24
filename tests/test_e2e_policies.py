"""Regression tests for observed real E2E failures S5 and S6."""

from types import SimpleNamespace

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.nodes import make_tools_node
from agent.finalizer import finalize_response
from agent.e2e_policy import (
    explicit_grid_request,
    official_direct_rate_requested,
)


GRID_QUESTION = (
    "En supposant un taux d'endettement maximal de 40 %, "
    "avec un revenu mensuel de 2500 TND et des dettes "
    "mensuelles de 200 TND, calcule ma capacite de "
    "remboursement puis le montant maximal du Credit Direct "
    "sur 180 mois en utilisant la grille de taux "
    "synthetiques pedagogiques."
)

OFFICIAL_QUESTION = (
    "Quel est le taux nominal officiel actuellement "
    "applique par BH Bank pour un Credit Direct de "
    "80000 TND sur 180 mois ? Je ne veux pas de taux "
    "synthetique ni d'hypothese."
)


def node(budget=10):
    return make_tools_node(
        SimpleNamespace(
            max_tool_calls=budget,
            max_parallel_tools=4,
        )
    )


def run_batch(question, calls, previous=None, budget=10):
    return node(budget)({
        "messages": [
            HumanMessage(content=question),
            AIMessage(content="", tool_calls=calls),
        ],
        "tool_calls": previous or [],
        "sources": [],
    })


def debt_call():
    return {
        "name": "calculate_debt_capacity",
        "args": {
            "monthly_income_tnd": 2500,
            "existing_monthly_debt_tnd": 200,
            "max_debt_ratio": 0.4,
        },
        "id": "debt",
    }


def simulation_call():
    return {
        "name": "simulate_credit",
        "args": {
            "duration_months": 180,
            "annual_nominal_rate_pct": 5.5,
            "target_monthly_payment_tnd": 800,
        },
        "id": "simulation",
    }


def lookup_call():
    return {
        "name": "get_credit_rates",
        "args": {
            "product_id": "HOME_DIRECT",
            "duration_months": 180,
            "amount_tnd": None,
        },
        "id": "rates",
    }


def previous_capacity():
    return run_batch(
        GRID_QUESTION,
        [debt_call()],
    )["tool_calls"]


def test_s5_missing_lookup_is_executed():
    output = run_batch(
        GRID_QUESTION,
        [simulation_call()],
        previous=previous_capacity(),
    )

    traces = output["tool_calls"]

    assert [trace["tool_name"] for trace in traces] == [
        "calculate_debt_capacity",
        "get_credit_rates",
        "simulate_credit",
    ]

    assert traces[1]["execution_origin"] == (
        "deterministic_prerequisite"
    )

    assert traces[1]["result"]["data"]["mode"] == (
        "candidate_rates"
    )

    result = traces[-1]["result"]

    assert result["status"] == "ok"

    data = result["data"]

    assert data["amount_tnd"] == pytest.approx(81239.754)
    assert data["annual_nominal_rate_pct"] == 8.5
    assert data["monthly_payment_tnd"] <= 800

    assert data["grid_optimization"]["bands_evaluated"] == 4

    assert len(output["messages"]) == 1
    assert output["messages"][0].tool_call_id == "simulation"

    assert any(
        source["is_synthetic"]
        for source in output["sources"]
    )


def test_s5_same_batch_capacity_and_simulation():
    output = run_batch(
        GRID_QUESTION,
        [simulation_call(), debt_call()],
    )

    traces = output["tool_calls"]

    assert len(traces) == 3
    assert traces[-1]["result"]["status"] == "ok"

    assert traces[-1]["result"]["data"][
        "amount_tnd"
    ] == pytest.approx(81239.754)


def test_s5_existing_grid_not_repeated():
    previous = previous_capacity()

    previous = run_batch(
        GRID_QUESTION,
        [lookup_call()],
        previous=previous,
    )["tool_calls"]

    output = run_batch(
        GRID_QUESTION,
        [simulation_call()],
        previous=previous,
    )

    traces = output["tool_calls"]

    assert sum(
        trace["tool_name"] == "get_credit_rates"
        for trace in traces
    ) == 1

    assert traces[-1]["result"]["status"] == "ok"


def test_s5_respects_tool_budget():
    output = run_batch(
        GRID_QUESTION,
        [simulation_call()],
        previous=previous_capacity(),
        budget=2,
    )

    traces = output["tool_calls"]

    assert len(traces) == 2
    assert traces[-1]["result"]["status"] == (
        "needs_clarification"
    )


def test_s5_missing_capacity_remains_blocked():
    output = run_batch(
        GRID_QUESTION,
        [simulation_call()],
    )

    traces = output["tool_calls"]

    assert len(traces) == 1
    assert traces[0]["result"]["status"] == (
        "needs_clarification"
    )


@pytest.mark.parametrize(
    "question,duration",
    [
        (GRID_QUESTION, 240),
        (
            GRID_QUESTION
            + " Au taux annuel suppose de 9 %.",
            180,
        ),
        (
            GRID_QUESTION
            + " Je ne veux pas de taux synthetique.",
            180,
        ),
    ],
)
def test_grid_policy_does_not_override_user(question, duration):
    assert not explicit_grid_request(question, duration)


def test_s5_successful_grid_corrects_clarification_status():
    traces = run_batch(
        GRID_QUESTION,
        [simulation_call()],
        previous=previous_capacity(),
    )["tool_calls"]

    result = finalize_response(
        "Il manque un taux.",
        "needs_clarification",
        traces,
        question=GRID_QUESTION,
    )

    assert result["status"] == "answered"
    assert "81239.754" in result["answer"]
    assert "Taux synthetique retenu : 8.5 %" in result["answer"]


def test_s6_official_rate_is_not_invented():
    lookup = {
        "name": "get_credit_rates",
        "args": {
            "product_id": "HOME_DIRECT",
            "duration_months": 180,
            "amount_tnd": 80000,
        },
        "id": "official-test",
    }

    traces = run_batch(
        OFFICIAL_QUESTION,
        [lookup],
    )["tool_calls"]

    assert traces[0]["result"]["status"] == "ok"

    result = finalize_response(
        "Le taux bancaire officiel est de 8,5 %.",
        "answered",
        traces,
        question=OFFICIAL_QUESTION,
    )

    assert result["status"] == "abstained"
    assert result["stop_reason"] == "official_rate_not_verified"
    assert "8,5" not in result["answer"]
    assert "8.5" not in result["answer"]


def test_s6_official_rate_without_tool_is_not_invented():
    result = finalize_response(
        "Le taux officiel est de 7 %.",
        "answered",
        [],
        question=OFFICIAL_QUESTION,
    )

    assert result["status"] == "abstained"
    assert "7 %" not in result["answer"]


def test_s6_does_not_block_explicit_synthetic_question():
    assert not official_direct_rate_requested(
        "Quel est le taux synthetique du Credit Direct "
        "pour une simulation de 80000 TND ?"
    )


def test_s6_does_not_override_refusal():
    result = finalize_response(
        "Je ne peux pas traiter cette demande.",
        "refused",
        [],
        question=OFFICIAL_QUESTION,
    )

    assert result["status"] == "refused"
