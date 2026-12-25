from copy import deepcopy
from uuid import uuid4

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.fast_financial import try_fast_financial
from agent.finalizer import finalize_response
from agent.graph import build_graph
from agent.settings import AgentSettings

from tests.test_agent import ScriptedModel, tool_call
from tests.test_hybrid_integration import FakeClassifier
from tests.test_sequential_workflow import (
    debt_call,
    simulation_call,
)


DIRECT = (
    "Simule un credit de 80000 TND sur 180 mois "
    "au taux annuel suppose de 9 %."
)

DEBT = (
    "Mon revenu mensuel est de 2500 TND et mes dettes "
    "mensuelles existantes sont de 200 TND. En supposant "
    "un taux d'endettement maximal de 40 %, calcule ma "
    "capacite mensuelle de remboursement."
)

INVERSE = (
    "Mon revenu mensuel est de 2500 TND et mes dettes "
    "mensuelles sont de 200 TND. En supposant un taux "
    "d'endettement maximal de 40 %, calcule ma capacite "
    "de remboursement puis le montant maximal que je "
    "peux emprunter sur 180 mois, avec un taux annuel "
    "suppose de 9 %."
)


def direct_call(amount=80000, duration=180, rate=9):
    return tool_call(
        "simulate_credit",
        {
            "amount_tnd": amount,
            "duration_months": duration,
            "annual_nominal_rate_pct": rate,
        },
    )


def execute(question, answers):

    settings = AgentSettings()
    model = ScriptedModel(answers)
    classifier = FakeClassifier()

    graph = build_graph(
        settings=settings,
        model=model,
        classifier=classifier,
    )

    state = graph.invoke(
        {
            "messages": [HumanMessage(content=question)],
            "sources": [],
            "tool_calls": [],
            "llm_calls": 0,
            "status": "running",
            "answer": "",
            "stop_reason": "",
        },
        config={
            "configurable": {"thread_id": uuid4().hex},
            "recursion_limit": 29,
        },
    )

    return state, model, classifier


@pytest.mark.parametrize(
    "question,first,expected",
    [
        (DIRECT, direct_call(), "811,413 TND"),
        (
            DEBT,
            AIMessage(content="", tool_calls=[debt_call()]),
            "800,000 TND",
        ),
        (
            INVERSE,
            AIMessage(
                content="",
                tool_calls=[debt_call(), simulation_call()],
            ),
            "78 874,727 TND",
        ),
    ],
)
def test_complete_calculation_finishes_without_extra_llm(
    question, first, expected
):
    state, model, classifier = execute(question, [first])

    assert state["status"] == "answered"
    assert state["llm_calls"] == 1
    assert len(model.inputs) == 1
    assert classifier.calls == 0
    assert expected in state["answer"]

    expected_result = finalize_response(
        "Calcul termine.",
        "answered",
        state["tool_calls"],
        question=question,
    )

    assert state["answer"] == expected_result["answer"]
    assert state["sources"] == expected_result["sources"]
    assert isinstance(state["messages"][-1], AIMessage)
    assert state["messages"][-1].content == state["answer"]


def test_independent_numeric_parameters():
    question = (
        "Simulez un pret de 60 000 TND sur 120 mois "
        "avec un taux annuel hypothetique de 8 %."
    )

    state, _, classifier = execute(
        question,
        [direct_call(60000, 120, 8)],
    )

    assert state["status"] == "answered"
    assert state["llm_calls"] == 1
    assert "60 000,000 TND" in state["answer"]
    assert classifier.calls == 0


def test_sequential_missing_simulation_continues():
    state, model, classifier = execute(
        INVERSE,
        [
            AIMessage(content="", tool_calls=[debt_call()]),
            AIMessage(content="", tool_calls=[simulation_call()]),
        ],
    )

    assert state["status"] == "answered"
    assert state["llm_calls"] == 2
    assert len(model.inputs) == 2
    assert classifier.calls == 0
    assert "78 874,727 TND" in state["answer"]


@pytest.mark.parametrize(
    "question",
    [
        DIRECT + " Et quels documents sont necessaires ?",
        DIRECT + " Compare avec un autre credit.",
        DIRECT + " Indique aussi le taux officiel de la banque.",
    ],
)
def test_composite_question_not_short_circuited(question):

    state, _, _ = execute(DIRECT, [direct_call()])

    assert try_fast_financial(
        {"messages": [HumanMessage(content=question)]},
        state["tool_calls"],
    ) is None


def test_parameter_mismatch_not_short_circuited():
    state, _, _ = execute(DIRECT, [direct_call()])

    traces = deepcopy(state["tool_calls"])
    traces[0]["arguments"]["amount_tnd"] = 90000

    assert try_fast_financial(
        {"messages": [HumanMessage(content=DIRECT)]},
        traces,
    ) is None


@pytest.mark.parametrize("status", ["error", "needs_clarification"])
def test_failed_tool_not_short_circuited(status):

    state, _, _ = execute(DIRECT, [direct_call()])

    traces = deepcopy(state["tool_calls"])
    traces[0]["result"]["status"] = status

    assert try_fast_financial(
        {"messages": [HumanMessage(content=DIRECT)]},
        traces,
    ) is None


def test_missing_provenance_not_short_circuited():

    state, _, _ = execute(DIRECT, [direct_call()])

    traces = deepcopy(state["tool_calls"])
    traces[0]["result"]["data"].pop("rate_origin")

    assert try_fast_financial(
        {"messages": [HumanMessage(content=DIRECT)]},
        traces,
    ) is None


def test_follow_up_preserves_normal_llm_routing():

    state, _, _ = execute(DIRECT, [direct_call()])

    assert try_fast_financial(
        {
            "messages": [
                HumanMessage(content="Bonjour"),
                AIMessage(content="Bonjour"),
                HumanMessage(content=DIRECT),
            ],
        },
        state["tool_calls"],
    ) is None
