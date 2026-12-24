from types import SimpleNamespace

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.nodes import make_tools_node
from agent.finalizer import finalize_response
from agent.workflow import get_available_payment


QUESTION = (
    "Mon revenu mensuel est de 2500 TND et mes dettes de 200 TND. "
    "Avec un taux d'endettement suppose de 40 % et un taux annuel "
    "suppose de 9 %, quel montant maximal puis-je emprunter "
    "sur 180 mois ?"
)


def debt_call(ratio=0.4):
    return {
        "name": "calculate_debt_capacity",
        "args": {
            "monthly_income_tnd": 2500,
            "existing_monthly_debt_tnd": 200,
            "max_debt_ratio": ratio,
        },
        "id": "debt",
    }


def simulation_call(target=None):
    return {
        "name": "simulate_credit",
        "args": {
            "duration_months": 180,
            "annual_nominal_rate_pct": 9,
            "amount_tnd": None,
            "target_monthly_payment_tnd": target,
        },
        "id": "simulation",
    }


def run_node(calls, previous=None):
    settings = SimpleNamespace(
        max_tool_calls=10,
        max_parallel_tools=4,
    )

    node = make_tools_node(settings)

    return node({
        "messages": [
            HumanMessage(content=QUESTION),
            AIMessage(content="", tool_calls=calls),
        ],
        "tool_calls": previous or [],
        "sources": [],
    })["tool_calls"]


@pytest.mark.parametrize("target", [None, 600, 1200])
def test_same_batch_uses_actual_capacity(target):

    # The simulation is deliberately requested first.
    traces = run_node([
        simulation_call(target),
        debt_call(),
    ])

    assert [trace["tool_name"] for trace in traces] == [
        "calculate_debt_capacity",
        "simulate_credit",
    ]

    assert get_available_payment(traces) == 800

    simulation = traces[1]

    assert simulation["arguments"]["target_monthly_payment_tnd"] == 800
    assert simulation["result"]["status"] == "ok"
    assert simulation["result"]["data"]["mode"] == "inverse"

    assert simulation["result"]["data"]["amount_tnd"] == pytest.approx(
        78874.727,
        abs=0.001,
    )


def test_separate_batches_use_actual_capacity():

    previous = run_node([debt_call()])

    traces = run_node(
        [simulation_call()],
        previous=previous,
    )

    assert traces[-1]["result"]["status"] == "ok"
    assert traces[-1]["arguments"]["target_monthly_payment_tnd"] == 800


def test_failed_debt_blocks_inverse_simulation():

    traces = run_node([
        debt_call(ratio=0.5),
        simulation_call(800),
    ])

    assert traces[0]["result"]["status"] == "needs_clarification"
    assert traces[1]["result"]["status"] == "needs_clarification"
    assert traces[1]["result"]["data"] == {}
    assert "capacity_required" in traces[1]["result"]["message"]


def test_missing_debt_blocks_inverse_simulation():

    traces = run_node([simulation_call(800)])

    assert traces[0]["result"]["status"] == "needs_clarification"

    final = finalize_response(
        "Le credit est calcule.",
        "answered",
        traces,
    )

    assert final["status"] == "needs_clarification"
