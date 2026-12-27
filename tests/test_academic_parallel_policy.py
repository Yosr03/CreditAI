import pytest

from threading import Barrier

from langchain_core.messages import HumanMessage

from agent.settings import AgentSettings
from agent.nodes import make_tools_node

from agent.parallel_policy import (
    parse_parallel,
    try_parallel_plan,
    try_parallel_finalization,
)


RATE_QUESTION = (
    "Pour un Credit Direct de 75000 TND sur 120 mois, "
    "indique le taux de la grille synthetique pedagogique "
    "et les garanties exigees par le document bancaire."
)

SIM_QUESTION = (
    "Calcule la mensualite d'un pret de 45000 TND sur "
    "96 mois avec un taux annuel suppose de 6 %, "
    "et indique independamment les renseignements "
    "demandes dans le formulaire habitat au sujet "
    "de l'intervenant."
)


@pytest.mark.parametrize(
    "question,expected_tool",
    [
        (RATE_QUESTION, "get_credit_rates"),
        (SIM_QUESTION, "simulate_credit"),
    ],
)
def test_independent_calls_in_one_message(question, expected_tool):
    state = {"messages": [HumanMessage(content=question)]}

    result = try_parallel_plan(state, [])

    calls = result["messages"][0].tool_calls

    assert len(calls) == 2
    assert calls[0]["name"] == expected_tool
    assert calls[1]["name"] == "search_credit_documents"


def test_parameters_are_not_hardcoded():
    plan = parse_parallel(SIM_QUESTION)

    assert plan["arguments"]["amount_tnd"] == 45000
    assert plan["arguments"]["duration_months"] == 96
    assert plan["arguments"]["annual_nominal_rate_pct"] == 6


@pytest.mark.parametrize(
    "question",
    [
        "Quel est le taux officiel du Credit Direct ?",
        "Calcule ma capacite puis simule un credit.",
        "Compare le Credit Direct et le PEL.",
    ],
)
def test_nonparallel_requests_preserved(question):
    assert parse_parallel(question) is None


def test_parallel_executor_uses_concurrent_workers():
    barrier = Barrier(2)

    def executor(name, arguments):
        # Both executions must reach the barrier concurrently.
        barrier.wait(timeout=3)

        return {
            "status": "ok",
            "data": {},
            "sources": [],
            "message": "Concurrent execution verified.",
        }

    human = HumanMessage(content=RATE_QUESTION)
    initial = {"messages": [human]}

    planned = try_parallel_plan(initial, [])

    state = {
        "messages": [human] + planned["messages"],
        "tool_calls": [],
        "sources": [],
    }

    result = make_tools_node(
        AgentSettings(),
        executor,
    )(state)

    traces = result["tool_calls"]

    assert len(traces) == 2
    assert all(
        trace["result"]["status"] == "ok"
        for trace in traces
    )


def test_failed_evidence_does_not_produce_complete_answer():
    state = {
        "messages": [HumanMessage(content=RATE_QUESTION)]
    }

    result = try_parallel_finalization(
        state,
        [
            {
                "tool_name": "get_credit_rates",
                "result": {"status": "ok"},
            },
            {
                "tool_name": "search_credit_documents",
                "result": {"status": "not_found"},
            },
        ],
    )

    assert result["status"] == "abstained"
