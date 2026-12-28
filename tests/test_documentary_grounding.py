import pytest

from langchain_core.messages import HumanMessage
from agent.documentary_policy import documentary_route
from agent.documentary_grounding import (
    try_documentary_finalization,
    select_evidence,
)


def execute(question, text, source="SRC001", synthetic=False):
    route = documentary_route(question)

    assert route is not None

    trace = {
        "tool_name": "search_credit_documents",
        "arguments": {
            "exact_reference": route[1],
        },
        "result": {
            "status": "ok",
            "sources": [{
                "source_id": source,
                "source_type": "document",
                "is_synthetic": synthetic,
            }],
            "data": {
                "retrieval_mode": "exact_reference",
                "passages": [{
                    "source_id": source,
                    "text": text,
                }],
            },
        },
    }

    return try_documentary_finalization(
        {"messages": [HumanMessage(content=question)]},
        [trace],
    )


@pytest.mark.parametrize("value", [15, 20, 25])
def test_self_financing_extracted_from_document(value):
    result = execute(
        "Quel autofinancement est exige dans le Credit Direct ?",
        f"Autofinancement exige : {value}%.",
    )

    assert result["status"] == "answered"
    assert f"{value}%" in result["answer"]


def test_guarantees_extractive():
    result = execute(
        "Quelles garanties exige le Credit Direct ?",
        "Hypotheque de premier rang.\nDomiciliation de salaire.",
    )

    assert result["status"] == "answered"
    assert "Hypotheque" in result["answer"]
    assert "Domiciliation" in result["answer"]


@pytest.mark.parametrize(
    "question,text",
    [
        (
            "Quel est le TAEG officiel du Credit Direct ?",
            "Le taux nominal est de 9%.",
        ),
        (
            "Quelle penalite de retard pour le Credit Direct ?",
            "La duree de remboursement est de 20 ans.",
        ),
        (
            "Quel delai pour debloquer le Credit Direct ?",
            "Le remboursement peut atteindre 20 ans.",
        ),
    ],
)
def test_insufficient_evidence_abstains(question, text):
    result = execute(question, text)

    assert result["status"] == "abstained"
    assert text not in result["answer"]


def test_parent_eligibility():
    result = execute(
        "Mon pere peut-il beneficier du PEL Classique ?",
        "Vous pouvez faire beneficier un de vos parents "
        "du credit habitat.",
        source="SRC002",
    )

    assert result["status"] == "answered"


def test_wrong_source_not_used():
    result = execute(
        "Quel autofinancement est exige dans le Credit Direct ?",
        "Autofinancement exige : 25%.",
        source="SRC002",
    )

    assert result is None


def test_synthetic_source_not_used():
    result = execute(
        "Quel autofinancement est exige dans le Credit Direct ?",
        "Autofinancement exige : 25%.",
        synthetic=True,
    )

    assert result is None


def test_affirmative_taeg_requires_actual_evidence():
    passages = [{"text": "TAEG applicable : 8,7%."}]
    evidence = select_evidence("taeg", passages)

    assert evidence == ["TAEG applicable : 8,7%."]


def test_nominal_rate_is_not_taeg():
    passages = [{"text": "Taux nominal : 8,7%."}]
    assert select_evidence("taeg", passages) == []


def test_repayment_duration_is_not_release_delay():
    passages = [{
        "text": "Remboursement sur une periode de 20 ans."
    }]
    assert select_evidence("release_delay", passages) == []
