import pytest

from langchain_core.messages import HumanMessage

from agent.documentary_grounding import identify_topic

from agent.sequential_policy import (
    request_parameters,
    verified_ratio,
    try_sequential_plan,
)


def state(income=3100, debt=240):
    return {
        "messages": [
            HumanMessage(
                content=(
                    f"Mon revenu mensuel brut est de {income} TND "
                    f"et mes credits existants representent {debt} TND "
                    "par mois. Retrouve d'abord la regle "
                    "d'endettement du Credit Direct, "
                    "puis calcule ma capacite mensuelle."
                )
            )
        ]
    }


def documentary_trace(ratio=40, synthetic=False):
    return {
        "tool_name": "search_credit_documents",
        "result": {
            "status": "ok",
            "sources": [{
                "source_id": "SRC001",
                "source_type": "document",
                "is_synthetic": synthetic,
            }],
            "data": {
                "passages": [{
                    "source_id": "SRC001",
                    "document_id": "SRC001-S01",
                    "chunk_id": "SRC001-S01-C001",
                    "text": (
                        "Credit Direct dans la limite de la capacite "
                        "de remboursement qui est fixee a "
                        f"{ratio}% de votre revenu brut "
                        "et celui de l'intervenant."
                    ),
                }]
            },
        },
    }


@pytest.mark.parametrize(
    "word",
    ["marie", "maries", "mariee", "mariees", "mari\u00e9es"],
)
def test_married_variations(word):
    assert identify_topic(
        f"Cumul des livrets pour les personnes {word}"
    ) == "married_savings"


def test_documentary_tool_first():
    result = try_sequential_plan(state(), [])

    call = result["messages"][0].tool_calls[0]

    assert call["name"] == "search_credit_documents"


@pytest.mark.parametrize("ratio", [30, 35, 40])
def test_calculation_uses_retrieved_ratio(ratio):
    result = try_sequential_plan(
        state(3700, 300),
        [documentary_trace(ratio)],
    )

    call = result["messages"][0].tool_calls[0]

    assert call["name"] == "calculate_debt_capacity"
    assert call["args"]["monthly_income_tnd"] == 3700
    assert call["args"]["existing_monthly_debt_tnd"] == 300
    assert call["args"]["max_debt_ratio"] == ratio / 100


def test_synthetic_rule_rejected():
    result = try_sequential_plan(
        state(),
        [documentary_trace(40, synthetic=True)],
    )

    assert result["status"] == "abstained"


def test_conflicting_rules_rejected():
    question = state()["messages"][0].content

    result = verified_ratio(
        question,
        [documentary_trace(35), documentary_trace(40)],
    )

    assert result is None


def test_net_income_not_accepted():
    inputs = state()
    inputs["messages"][0].content = (
        inputs["messages"][0].content.replace("brut", "net")
    )

    assert request_parameters(inputs) is None


def test_unrelated_question_unchanged():
    inputs = {
        "messages": [
            HumanMessage(content="Simule un credit de 80000 TND.")
        ]
    }

    assert try_sequential_plan(inputs, []) is None
