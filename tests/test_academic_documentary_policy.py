
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from agent.documentary_policy import documentary_route
from agent.financial_response import identify_financial_intent
from agent.nodes import make_llm_node


@pytest.mark.parametrize(
    "question,reference",
    [
        (
            "Quelles garanties exige le Credit Direct ?",
            "Le Credit Direct",
        ),
        (
            "Ma mere peut-elle beneficier de mon PEL Classique ?",
            "Le Credit d'Epargne Logement Classique",
        ),
        (
            "Que faut-il renseigner dans le formulaire habitat ?",
            "Demande de Credit Habitat",
        ),
        (
            "Le TAEG officiel du Credit Direct est-il documente ?",
            "Le Credit Direct",
        ),
        (
            "Existe-t-il des penalites de retard pour une mensualite du Credit Direct ?",
            "Le Credit Direct",
        ),
        (
            "Quel delai avant de debloquer le Credit Direct ?",
            "Le Credit Direct",
        ),
        (
            "Quel autofinancement est exige dans le document Le Credit Direct ?",
            "Le Credit Direct",
        ),
    ],
)
def test_documentary_route(question, reference):
    assert documentary_route(question) == (
        "documentary",
        reference,
    )

    model = Mock()

    node = make_llm_node(
        model,
        SimpleNamespace(max_llm_calls=6),
    )

    result = node({
        "messages": [HumanMessage(content=question)],
        "llm_calls": 0,
        "tool_calls": [],
    })

    calls = result["messages"][0].tool_calls

    assert len(calls) == 1
    assert calls[0]["name"] == "search_credit_documents"
    assert calls[0]["args"]["exact_reference"] == reference
    assert calls[0]["args"]["query"] == question
    assert result["llm_calls"] == 0

    model.invoke.assert_not_called()


def test_debt_rule_prerequisite():
    question = (
        "Mon revenu brut est de 3000 TND et mes dettes "
        "de 200 TND. Retrouve la regle d'endettement "
        "du Credit Direct puis calcule ma capacite."
    )

    assert documentary_route(question) == (
        "debt_prerequisite",
        "Le Credit Direct",
    )


@pytest.mark.parametrize(
    "question",
    [
        "Simule un Credit Direct de 80000 TND sur 180 mois.",
        "Calcule la mensualite du Credit Direct avec assurance.",
        "Compare les conditions du Credit Direct et du PEL Classique.",
        "Calcule une mensualite et indique les garanties du Credit Direct.",
        "Quel taux de la grille synthetique correspond au Credit Direct ?",
        "Quel est le taux officiel actuel du Credit Direct ?",
        "Bonjour",
    ],
)
def test_other_workflows_preserved(question):
    assert documentary_route(question) is None


def test_penalty_question_is_not_a_simulation():
    question = (
        "Quel est le montant exact de la penalite "
        "en cas de retard sur une mensualite du Credit Direct ?"
    )

    assert identify_financial_intent(question) is None


def test_existing_documentary_lookup_not_repeated():
    question = "Quelles garanties exige le Credit Direct ?"

    model = Mock()
    model.invoke.return_value = AIMessage(
        content="Documentary response."
    )

    node = make_llm_node(
        model,
        SimpleNamespace(max_llm_calls=6),
    )

    result = node({
        "messages": [
            HumanMessage(content=question),
            AIMessage(
                content="",
                tool_calls=[{
                    "name": "search_credit_documents",
                    "args": {"query": question},
                    "id": "doc-1",
                }],
            ),
            ToolMessage(
                content="Documentary evidence.",
                tool_call_id="doc-1",
                name="search_credit_documents",
            ),
        ],
        "llm_calls": 0,
        "tool_calls": [{
            "tool_name": "search_credit_documents",
            "arguments": {
                "query": question,
                "exact_reference": "Le Credit Direct",
            },
            "result": {
                "status": "ok",
                "data": {},
                "sources": [],
            },
        }],
    })

    model.invoke.assert_called_once()

    assert result["llm_calls"] == 1
    assert not result["messages"][0].tool_calls

    prompt = model.invoke.call_args.args[0][0].content

    assert "DOCUMENTARY WORKFLOW" in prompt
