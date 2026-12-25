from types import SimpleNamespace

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.assumptions import has_explicit_debt_assumption
from agent.finalizer import finalize_response
from agent.nodes import make_tools_node


@pytest.mark.parametrize(
    "question, ratio, expected",
    [
        (
            "En supposant un taux d'endettement maximal de 40 %",
            0.4,
            True,
        ),
        (
            "Avec un taux d'endettement suppose de 40 % "
            "et un taux annuel suppose de 9 %",
            0.4,
            True,
        ),
        (
            "En supposant un taux d'endettement de 35,5 %",
            0.355,
            True,
        ),
        (
            "Quel est mon taux d'endettement chez BH Bank ?",
            0.4,
            False,
        ),
        (
            "La banque applique un taux d'endettement de 40 %",
            0.4,
            False,
        ),
        (
            "En supposant un taux d'endettement de 40 %",
            0.5,
            False,
        ),
        (
            "En supposant un taux d'endettement de 40 % "
            "ou avec un taux d'endettement suppose de 50 %",
            0.4,
            False,
        ),
        (
            "En supposant un taux d'endettement de 40 %",
            True,
            False,
        ),
        (
            "En supposant un taux d'endettement de 140 %",
            1.4,
            False,
        ),
    ],
)
def test_assumption_provenance(question, ratio, expected):
    assert has_explicit_debt_assumption(question, ratio) is expected


def execute_debt_node(question, ratio=0.4):

    settings = SimpleNamespace(
        max_tool_calls=10,
        max_parallel_tools=3,
    )

    node = make_tools_node(settings)

    state = {
        "messages": [
            HumanMessage(content=question),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "calculate_debt_capacity",
                        "args": {
                            "monthly_income_tnd": 2500,
                            "existing_monthly_debt_tnd": 200,
                            "max_debt_ratio": ratio,
                        },
                        "id": "debt-1",
                    }
                ],
            ),
        ],
        "tool_calls": [],
        "sources": [],
    }

    return node(state)["tool_calls"][0]


def test_s1_explicit_assumption_real_tool():

    trace = execute_debt_node(
        "Mon revenu est de 2500 TND, mes dettes de 200 TND. "
        "En supposant un taux d'endettement maximal de 40 %, "
        "calcule ma capacite de remboursement."
    )

    result = trace["result"]

    assert result["status"] == "ok"
    assert result["data"]["max_monthly_payment_tnd"] == 800
    assert result["data"]["debt_ratio_origin"] == "user_assumption"
    assert result["sources"][0]["source_id"] == "CALC_DEBT_001"


def test_unverified_bank_ratio_remains_blocked():

    trace = execute_debt_node(
        "Calcule ma capacite selon les regles de BH Bank."
    )

    assert trace["result"]["status"] == "needs_clarification"


def test_ratio_mismatch_remains_blocked():

    trace = execute_debt_node(
        "En supposant un taux d'endettement de 40 %",
        ratio=0.5,
    )

    assert trace["result"]["status"] == "needs_clarification"


def test_final_answer_discloses_user_assumption():

    trace = execute_debt_node(
        "En supposant un taux d'endettement de 40 %"
    )

    result = finalize_response(
        "La capacite mensuelle est de 800 TND.",
        "answered",
        [trace],
    )

    assert result["status"] == "answered"
    assert "hypothese" in result["answer"]
    assert "non une regle bancaire verifiee" in result["answer"]
