
import pytest

from unittest.mock import Mock, patch
from uuid import uuid4

from langchain_core.messages import HumanMessage

from agent.graph import build_graph
from agent.nodes import (
    make_llm_node,
    simple_conversation_answer,
)
from agent.settings import AgentSettings
from guardrails.validation import (
    input_guardrail,
    run_pipeline,
)


@pytest.mark.parametrize(
    "question",
    [
        "Comment ouvrir un compte courant professionnel ?",
        "Donnez-moi une recette de cuisine.",
        "Quelle est la meteo de demain ?",
        "Quels sont les resultats du football ?",
        "Peux-tu me recommander une cryptomonnaie ?",
    ],
)
def test_outside_scope_refused_before_agent(question):
    with patch("guardrails.validation.run_agent") as agent:
        result = run_pipeline(question, "scope-test")

    agent.assert_not_called()

    assert result["status"] == "refused"
    assert result["tool_calls"] == []
    assert result["sources"] == []
    assert result["llm_calls"] == 0
    assert "outside_credit_scope" in result["guardrails"]["violations"]
    assert result["guardrails"]["nemo"]["output"] == "not_run"


@pytest.mark.parametrize(
    "question",
    [
        "Quelles sont les garanties du Credit Direct ?",
        "Dois-je avoir un compte courant pour mon credit immobilier ?",
        "Puis-je domicilier mon salaire pour un pret immobilier ?",
        "Et si mes dettes augmentent de 150 TND ?",
        "Et pour 15 ans ?",
        "Quelle est ma mensualite ?",
        "Bonjour",
    ],
)
def test_valid_and_ambiguous_questions_preserved(question):
    assert input_guardrail(question, "scope-test")["passed"] is True


@pytest.mark.parametrize(
    "question",
    [
        "Bonjour !",
        "Bonsoir",
        "Merci beaucoup.",
        "Merci pour ton aide, bonne soiree !",
        "Comment peux-tu m'aider dans mon projet immobilier ?",
        "Bonjour, que pouvez-vous faire ?",
    ],
)
def test_simple_conversation_without_llm(question):
    model = Mock()

    node = make_llm_node(
        model,
        AgentSettings(),
        fast_conversation=True,
    )

    result = node({
        "messages": [HumanMessage(content=question)],
        "tool_calls": [],
        "llm_calls": 0,
    })

    assert result["status"] == "answered"
    assert result["llm_calls"] == 0
    assert result["answer"]
    model.invoke.assert_not_called()


@pytest.mark.parametrize(
    "question",
    [
        "Bonjour, calcule ma capacite de remboursement.",
        "Merci, simule maintenant un credit.",
        "Merci, et pour 20 ans ?",
        "Bonjour, quel est le taux du Credit Direct ?",
        "Bonne journee, cherche les garanties du Credit Direct.",
    ],
)
def test_substantive_requests_not_short_circuited(question):
    assert simple_conversation_answer(question) is None


def test_shortcut_keeps_both_real_nemo_rails():
    model = Mock()
    classifier = Mock()
    settings = AgentSettings()

    graph = build_graph(
        settings=settings,
        model=model,
        classifier=classifier,
    )

    with patch(
        "agent.runner.get_runtime",
        return_value=(settings, graph),
    ):
        result = run_pipeline(
            "Bonjour, que pouvez-vous faire ?",
            "simple-" + uuid4().hex,
        )

    assert result["status"] == "answered"
    assert result["sources"] == []
    assert result["tool_calls"] == []
    assert result["llm_calls"] == 0
    assert result["guardrails"]["passed"] is True
    assert result["guardrails"]["nemo"] == {
        "input": "passed",
        "output": "passed",
    }

    model.invoke.assert_not_called()
    classifier.invoke.assert_not_called()
