from copy import deepcopy

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.fast_financial import try_fast_financial

from tests.test_fast_financial import execute

from tests.test_e2e_policies import (
    GRID_QUESTION,
    OFFICIAL_QUESTION,
    debt_call,
    simulation_call,
    lookup_call,
)


def grid_state():

    return execute(
        GRID_QUESTION,
        [
            AIMessage(
                content="",
                tool_calls=[
                    debt_call(),
                    simulation_call(),
                ],
            ),
        ],
    )


def official_call():

    return AIMessage(
        content="",
        tool_calls=[
            {
                "name": "get_credit_rates",
                "args": {
                    "product_id": "HOME_DIRECT",
                    "duration_months": 180,
                    "amount_tnd": 80000,
                },
                "id": "official-rate",
                "type": "tool_call",
            },
        ],
    )


def try_fast(question, traces):

    return try_fast_financial(
        {"messages": [HumanMessage(content=question)]},
        traces,
    )


def test_grid_same_batch_finishes_without_extra_llm():

    state, model, classifier = grid_state()

    assert state["status"] == "answered"
    assert state["llm_calls"] == 1
    assert len(model.inputs) == 1
    assert classifier.calls == 0

    assert "81239.754" in state["answer"]
    assert "8.5 %" in state["answer"]
    assert "4 tranches" in state["answer"]
    assert "syntheti" in state["answer"]
    assert "hypothese" in state["answer"]

    assert any(
        source["is_synthetic"]
        for source in state["sources"]
    )


def test_grid_separate_batches_preserve_dependencies():

    state, model, classifier = execute(
        GRID_QUESTION,
        [
            AIMessage(
                content="",
                tool_calls=[debt_call()],
            ),
            AIMessage(
                content="",
                tool_calls=[simulation_call()],
            ),
        ],
    )

    assert state["status"] == "answered"
    assert state["llm_calls"] == 2
    assert classifier.calls == 0

    assert "81239.754" in state["answer"]


def test_grid_lookup_before_debt_supported():

    state, _, _ = execute(
        GRID_QUESTION,
        [
            AIMessage(
                content="",
                tool_calls=[lookup_call()],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    debt_call(),
                    simulation_call(),
                ],
            ),
        ],
    )

    assert state["status"] == "answered"
    assert state["llm_calls"] == 2


@pytest.mark.parametrize(
    "mutation",
    ["missing", "incomplete", "wrong_amount", "failed"],
)
def test_invalid_grid_falls_back(mutation):

    state, _, _ = grid_state()

    traces = deepcopy(state["tool_calls"])

    if mutation == "missing":
        traces.pop(1)

    elif mutation == "incomplete":
        traces[-1]["result"]["data"][
            "grid_optimization"
        ]["complete"] = False

    elif mutation == "wrong_amount":
        traces[-1]["result"]["data"]["amount_tnd"] = 99999

    elif mutation == "failed":
        traces[-1]["result"]["status"] = "error"

    assert try_fast(GRID_QUESTION, traces) is None


def test_grid_composite_request_preserves_normal_routing():

    state, _, _ = grid_state()

    assert try_fast(
        GRID_QUESTION + " Et quels documents faut-il fournir ?",
        state["tool_calls"],
    ) is None


def test_official_rate_abstains_without_extra_llm():

    state, model, classifier = execute(
        OFFICIAL_QUESTION,
        [official_call()],
    )

    assert state["status"] == "abstained"
    assert state["llm_calls"] == 1
    assert classifier.calls == 0

    assert "8,5" not in state["answer"]
    assert "8.5" not in state["answer"]
    assert "verifiee" in state["answer"]


def test_official_rate_request_amount_must_match():

    state, _, _ = execute(
        OFFICIAL_QUESTION,
        [official_call()],
    )

    assert try_fast(
        OFFICIAL_QUESTION.replace("80000", "90000"),
        state["tool_calls"],
    ) is None


def test_real_synthetic_question_does_not_abstain_early():

    state, _, _ = execute(
        OFFICIAL_QUESTION,
        [official_call()],
    )

    assert try_fast(
        "Quel est le taux synthetique de simulation ?",
        state["tool_calls"],
    ) is None
