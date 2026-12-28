import json
import pytest

from langchain_core.messages import (
    HumanMessage,
    AIMessage,
    ToolMessage,
)

from tools.debt_tool import calculate_debt_capacity

from agent.memory_policy import (
    resolve_memory,
    try_memory_plan,
    contextual_debt_authorized,
    try_memory_finalization,
)


FIRST = (
    "Mon revenu mensuel est de 3600 TND, "
    "mes dettes de 300 TND par mois. "
    "En supposant un taux d'endettement maximal "
    "de 35 %, calcule ma capacite mensuelle."
)

FOLLOW = (
    "Et si mes dettes mensuelles augmentent de 100 TND ? "
    "Garde le meme revenu et le meme taux suppose. "
    "Recalcule ma capacite."
)


def calculation(income, debt, ratio):
    args = {
        "monthly_income_tnd": income,
        "existing_monthly_debt_tnd": debt,
        "max_debt_ratio": ratio,
    }

    result = calculate_debt_capacity(**args)
    result["data"]["debt_ratio_origin"] = "user_assumption"

    return args, result


def history():
    args, result = calculation(3600, 300, 0.35)

    return [
        HumanMessage(content=FIRST),
        AIMessage(
            content="",
            tool_calls=[{
                "name": "calculate_debt_capacity",
                "args": args,
                "id": "previous-debt",
                "type": "tool_call",
            }],
        ),
        ToolMessage(
            content=json.dumps(result),
            name="calculate_debt_capacity",
            tool_call_id="previous-debt",
        ),
        AIMessage(content="Calcul precedent effectue."),
        HumanMessage(content=FOLLOW),
    ]


def test_memory_reuses_verified_parameters():
    state = {"messages": history()}

    plan = try_memory_plan(state, [])

    args = plan["messages"][0].tool_calls[0]["args"]

    assert args["monthly_income_tnd"] == 3600
    assert args["existing_monthly_debt_tnd"] == 400
    assert args["max_debt_ratio"] == 0.35


def test_contextual_authorization_requires_exact_parameters():
    state = {"messages": history()}

    assert contextual_debt_authorized(
        state, {
            "monthly_income_tnd": 3600,
            "existing_monthly_debt_tnd": 400,
            "max_debt_ratio": 0.35,
        }
    )

    assert not contextual_debt_authorized(
        state, {
            "monthly_income_tnd": 3600,
            "existing_monthly_debt_tnd": 400,
            "max_debt_ratio": 0.40,
        }
    )


def test_fresh_conversation_has_no_memory():
    result = try_memory_plan(
        {"messages": [HumanMessage(content=FOLLOW)]},
        [],
    )

    assert result["status"] == "needs_clarification"


def test_unverified_previous_result_rejected():
    messages = history()

    result = json.loads(messages[2].content)
    result["data"]["debt_ratio_origin"] = "documentary_rule"

    messages[2].content = json.dumps(result)

    recognized, context = resolve_memory({
        "messages": messages
    })

    assert recognized
    assert context is None


def test_modified_historical_parameters_rejected():
    messages = history()
    result = json.loads(messages[2].content)
    result["data"]["existing_monthly_debt_tnd"] = 999
    messages[2].content = json.dumps(result)

    recognized, context = resolve_memory({
        "messages": messages
    })

    assert recognized
    assert context is None


def test_unrelated_turn_resets_context():
    messages = history()

    messages.insert(
        4, HumanMessage(content="Bonjour")
    )

    messages.insert(
        5, AIMessage(content="Bonjour")
    )

    recognized, context = resolve_memory({
        "messages": messages
    })

    assert recognized
    assert context is None


def test_contextual_finalization_uses_actual_calculation():
    args, result = calculation(3600, 400, 0.35)

    output = try_memory_finalization(
        {"messages": history()},
        [{
            "tool_name": "calculate_debt_capacity",
            "arguments": args,
            "result": result,
        }],
    )

    assert output["status"] == "answered"
    assert "860,000 TND" in output["answer"]


def test_debt_decrease():
    messages = history()

    messages[-1].content = FOLLOW.replace(
        "augmentent", "diminuent",
    )

    recognized, context = resolve_memory({
        "messages": messages
    })

    assert recognized
    assert context["debt"] == 200
