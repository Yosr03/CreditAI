"""Targeted tests for general documentary routing."""

from types import SimpleNamespace
from unittest.mock import Mock

from langchain_core.messages import AIMessage, HumanMessage

from agent.nodes import (
    documentary_duration_reference,
    make_llm_node,
)


def test_direct_duration_reference():
    assert documentary_duration_reference(
        "Quelle est la duree maximale du Credit Direct ?"
    ) == "Le Credit Direct"


def test_savings_duration_reference():
    assert documentary_duration_reference(
        "Quelle est la duree maximale du PEL Classique ?"
    ) == "Le Credit d'Epargne Logement Classique"


def test_simulation_not_rerouted():
    assert documentary_duration_reference(
        "Simule un Credit Direct de 80000 TND sur la duree maximale."
    ) is None


def test_composite_question_not_rerouted():
    assert documentary_duration_reference(
        "Quelle est la duree maximale du Credit Direct "
        "et son montant maximum ?"
    ) is None


def test_unknown_product_not_rerouted():
    assert documentary_duration_reference(
        "Quelle est la duree maximale du credit ?"
    ) is None


def test_multiple_products_not_rerouted():
    assert documentary_duration_reference(
        "Quelle est la duree maximale du Credit Direct "
        "ou du PEL Classique ?"
    ) is None


def test_documentary_tool_selected_without_llm():
    model = Mock()

    settings = SimpleNamespace(max_llm_calls=6)

    node = make_llm_node(model, settings)

    question = "Quelle est la duree maximale du Credit Direct ?"

    result = node({
        "messages": [HumanMessage(content=question)],
        "tool_calls": [],
        "llm_calls": 0,
    })

    calls = result["messages"][0].tool_calls

    assert len(calls) == 1
    assert calls[0]["name"] == "search_credit_documents"
    assert calls[0]["args"]["query"] == question
    assert calls[0]["args"]["exact_reference"] == "Le Credit Direct"
    assert result["llm_calls"] == 0

    model.invoke.assert_not_called()


def test_existing_retrieval_not_repeated():
    model = Mock()
    model.invoke.return_value = AIMessage(
        content="Documentary response."
    )

    settings = SimpleNamespace(max_llm_calls=6)

    node = make_llm_node(model, settings)

    result = node({
        "messages": [
            HumanMessage(
                content="Quelle est la duree maximale du Credit Direct ?"
            )
        ],
        "tool_calls": [
            {
                "tool_name": "search_credit_documents",
                "result": {
                    "status": "ok",
                    "data": {},
                },
            }
        ],
        "llm_calls": 0,
    })

    model.invoke.assert_not_called()
    assert result["status"] == "abstained"



def documentary_trace(text, source_id="SRC001"):
    return {
        "tool_name": "search_credit_documents",
        "arguments": {
            "exact_reference": "Le Credit Direct",
        },
        "result": {
            "status": "ok",
            "data": {
                "retrieval_mode": "exact_reference",
                "passages": [
                    {
                        "source_id": source_id,
                        "text": text,
                    }
                ],
            },
            "sources": [
                {
                    "source_id": source_id,
                    "source_type": "document",
                    "is_synthetic": False,
                }
            ],
        },
    }


def test_duration_extracted_from_evidence():
    from agent.nodes import extract_documentary_duration

    trace = documentary_trace(
        "Credit sans plafond, remboursable sur "
        "une periode pouvant atteindre 20 ans."
    )

    assert extract_documentary_duration(
        "Le Credit Direct", [trace]
    ) == (20, "ans", "SRC001")


def test_duration_is_not_hardcoded():
    from agent.nodes import extract_documentary_duration

    trace = documentary_trace(
        "Credit remboursable sur une periode "
        "pouvant atteindre 17 ans."
    )

    assert extract_documentary_duration(
        "Le Credit Direct", [trace]
    ) == (17, "ans", "SRC001")


def test_insurance_duration_not_used():
    from agent.nodes import extract_documentary_duration

    trace = documentary_trace(
        "Assurance couvrant les echeances pendant "
        "une duree allant jusqu'a 33 mois."
    )

    assert extract_documentary_duration(
        "Le Credit Direct", [trace]
    ) is None


def test_wrong_document_source_not_used():
    from agent.nodes import extract_documentary_duration

    trace = documentary_trace(
        "Remboursable sur une periode pouvant atteindre 25 ans.",
        source_id="SRC002",
    )

    assert extract_documentary_duration(
        "Le Credit Direct", [trace]
    ) is None


def test_conflicting_durations_abstain():
    from agent.nodes import extract_documentary_duration

    traces = [
        documentary_trace(
            "Remboursable sur une periode pouvant atteindre 20 ans."
        ),
        documentary_trace(
            "Remboursable sur une periode pouvant atteindre 25 ans."
        ),
    ]

    assert extract_documentary_duration(
        "Le Credit Direct", traces
    ) is None


def test_synthetic_source_not_used():
    from agent.nodes import extract_documentary_duration

    trace = documentary_trace(
        "Remboursable sur une periode pouvant atteindre 20 ans."
    )

    trace["result"]["sources"][0]["is_synthetic"] = True

    assert extract_documentary_duration(
        "Le Credit Direct", [trace]
    ) is None


def test_grounded_response_without_extra_generation():
    model = Mock()

    node = make_llm_node(
        model,
        SimpleNamespace(max_llm_calls=6),
    )

    result = node({
        "messages": [
            HumanMessage(
                content="Quelle est la duree maximale du Credit Direct ?"
            )
        ],
        "tool_calls": [
            documentary_trace(
                "Credit sans plafond, remboursable sur "
                "une periode pouvant atteindre 20 ans."
            )
        ],
        "llm_calls": 0,
    })

    assert result["status"] == "answered"
    assert "20 ans" in result["answer"]
    assert "SRC001" in result["answer"]
    assert "sans plafond" not in result["answer"]

    model.invoke.assert_not_called()
