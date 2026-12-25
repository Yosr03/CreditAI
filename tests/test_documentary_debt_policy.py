from types import SimpleNamespace

import pytest

from langchain_core.messages import AIMessage, HumanMessage

from agent.debt_policy import find_verified_debt_rule
from agent.nodes import make_tools_node


DIRECT_QUESTION = (
    "Pour le Credit Direct de la BH Bank, mon revenu mensuel brut "
    "est de 2500 TND et mes dettes sont de 200 TND. "
    "Calcule ma capacite selon la regle documentaire."
)


def documentary_trace(
    product="direct",
    synthetic=False,
    text=None,
):

    if product == "direct":
        source_id = "SRC001"
        document_id = "SRC001-S01"
        chunk_id = "SRC001-S01-C001"
        passage_text = (
            "Le credit direct est limite a la capacite de "
            "remboursement qui est fixee a 40 % de votre revenu "
            "brut et celui de l'intervenant."
        )

    else:
        source_id = "SRC002"
        document_id = "SRC002-S06"
        chunk_id = "SRC002-S06-C001"
        passage_text = (
            "Les points forts du PEL Classique : "
            "dans la limite de 40 % de votre revenu brut "
            "et celui de l'intervenant."
        )

    return {
        "tool_name": "search_credit_documents",
        "result": {
            "status": "ok",
            "data": {
                "answerability_verified": False,
                "passages": [
                    {
                        "source_id": source_id,
                        "document_id": document_id,
                        "chunk_id": chunk_id,
                        "text": text or passage_text,
                    }
                ],
            },
            "sources": [
                {
                    "source_id": source_id,
                    "source_type": "document",
                    "is_synthetic": synthetic,
                }
            ],
        },
    }


def test_direct_rule_without_global_answerability_claim():

    evidence = find_verified_debt_rule(
        [documentary_trace()],
        DIRECT_QUESTION,
        0.4,
    )

    assert evidence is not None
    assert evidence["chunk_id"] == "SRC001-S01-C001"
    assert evidence["max_debt_ratio"] == 0.4


def test_savings_documentary_rule():

    evidence = find_verified_debt_rule(
        [documentary_trace(product="savings")],
        "Mon revenu brut est de 2500 TND. "
        "Simule ma capacite pour le PEL Classique.",
        0.4,
    )

    assert evidence is not None
    assert evidence["source_id"] == "SRC002"


@pytest.mark.parametrize(
    "question, ratio, synthetic",
    [
        (DIRECT_QUESTION, 0.5, False),
        (
            "Pour le PEL Classique, mon revenu brut est de 2500 TND.",
            0.4,
            False,
        ),
        (
            "Pour le Credit Direct, mon revenu est de 2500 TND.",
            0.4,
            False,
        ),
        (
            "Pour le Credit Direct, mon revenu net est de 2500 TND.",
            0.4,
            False,
        ),
        (DIRECT_QUESTION, 0.4, True),
    ],
)
def test_unsupported_documentary_rule_is_rejected(
    question,
    ratio,
    synthetic,
):
    assert find_verified_debt_rule(
        [documentary_trace(synthetic=synthetic)],
        question,
        ratio,
    ) is None


def test_unrelated_passage_is_not_proof():

    trace = documentary_trace(
        text="Le credit direct peut etre rembourse sur 20 ans."
    )

    assert find_verified_debt_rule(
        [trace],
        DIRECT_QUESTION,
        0.4,
    ) is None


def test_real_rag_then_real_debt_calculation():

    node = make_tools_node(SimpleNamespace(
        max_tool_calls=10,
        max_parallel_tools=3,
    ))

    result = node({
        "messages": [
            HumanMessage(content=DIRECT_QUESTION),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "calculate_debt_capacity",
                        "args": {
                            "monthly_income_tnd": 2500,
                            "existing_monthly_debt_tnd": 200,
                            "max_debt_ratio": 0.4,
                        },
                        "id": "debt",
                    },
                    {
                        "name": "search_credit_documents",
                        "args": {
                            "query": (
                                "capacite de remboursement "
                                "40 pour cent revenu brut"
                            ),
                            "exact_reference": "Le Credit Direct",
                        },
                        "id": "document",
                    },
                ],
            ),
        ],
        "tool_calls": [],
        "sources": [],
    })

    traces = result["tool_calls"]

    assert [trace["tool_name"] for trace in traces] == [
        "search_credit_documents",
        "calculate_debt_capacity",
    ]

    assert (
        traces[0]["result"]["data"]["answerability_verified"]
        is False
    )

    debt = traces[1]["result"]

    assert debt["status"] == "ok"
    assert debt["data"]["max_monthly_payment_tnd"] == 800
    assert debt["data"]["debt_ratio_origin"] == "documentary_rule"

    assert debt["data"]["debt_rule_evidence"]["chunk_id"] == (
        "SRC001-S01-C001"
    )
