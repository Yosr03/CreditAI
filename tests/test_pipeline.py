from unittest.mock import patch

import pytest

from guardrails.validation import (
    SYNTHETIC_WARNING,
    input_guardrail,
    output_guardrail,
    run_pipeline,
)


def valid_agent_result(thread_id):
    return {
        "answer": "Voici la reponse.",
        "status": "answered",
        "sources": [],
        "tool_calls": [],
        "llm_calls": 1,
        "latency_ms": 12.5,
        "thread_id": thread_id,
    }


def test_input_guardrail_accepts_valid_input():
    result = input_guardrail("Quel est le credit ?", "session-1")
    assert result["passed"] is True
    assert result["violations"] == []


@pytest.mark.parametrize(
    "question,thread_id,expected",
    [
        ("", "session-1", "empty_question"),
        (None, "session-1", "invalid_question_type"),
        ("Question", "", "invalid_thread_id"),
        ("Question", None, "invalid_thread_id"),
    ],
)
def test_input_guardrail_rejects_invalid_input(question, thread_id, expected):
    result = input_guardrail(question, thread_id)
    assert result["passed"] is False
    assert expected in result["violations"]


def test_input_guardrail_rejects_oversized_question():
    result = input_guardrail("x" * 10001, "session-1")
    assert result["passed"] is False
    assert "question_too_long" in result["violations"]


def test_output_guardrail_accepts_valid_result():
    result = output_guardrail(valid_agent_result("session-1"), "session-1")
    assert result["passed"] is True
    assert result["result"]["status"] == "answered"


def test_output_guardrail_rejects_missing_fields():
    result = output_guardrail({"answer": "Incomplete"}, "session-1")
    assert result["passed"] is False
    assert any(item.startswith("missing_field:") for item in result["violations"])


def test_output_guardrail_rejects_thread_mismatch():
    result = output_guardrail(valid_agent_result("other"), "session-1")
    assert result["passed"] is False
    assert "thread_id_mismatch" in result["violations"]


def test_output_guardrail_rejects_invalid_llm_count():
    agent_result = valid_agent_result("session-1")
    agent_result["llm_calls"] = -1
    result = output_guardrail(agent_result, "session-1")
    assert result["passed"] is False
    assert "invalid_llm_calls" in result["violations"]


def test_output_guardrail_discloses_synthetic_sources():
    agent_result = valid_agent_result("session-1")
    agent_result["sources"] = [{
        "source_id": "SYN001",
        "source_type": "structured",
        "title": "Synthetic rates",
        "reference": "Academic simulation",
        "page": None,
        "url": None,
        "is_synthetic": True,
    }]

    result = output_guardrail(agent_result, "session-1")

    assert result["passed"] is True
    assert SYNTHETIC_WARNING in result["result"]["answer"]


def test_pipeline_calls_agent_after_valid_input():
    expected = valid_agent_result("session-1")

    with patch("guardrails.validation.run_agent", return_value=expected) as agent:
        result = run_pipeline("Question valide", "session-1")

    agent.assert_called_once_with("Question valide", "session-1")
    assert result["status"] == "answered"
    assert result["guardrails"]["passed"] is True
    assert set((
        "answer", "status", "sources", "tool_calls",
        "llm_calls", "latency_ms", "thread_id",
    )).issubset(result)


def test_pipeline_does_not_call_agent_for_invalid_input():
    with patch("guardrails.validation.run_agent") as agent:
        result = run_pipeline("", "session-1")

    agent.assert_not_called()
    assert result["status"] == "needs_clarification"
    assert result["guardrails"]["passed"] is False


def test_pipeline_fails_closed_on_invalid_agent_output():
    with patch(
        "guardrails.validation.run_agent",
        return_value={"answer": "Bad response"},
    ):
        result = run_pipeline("Question valide", "session-1")

    assert result["status"] == "error"
    assert result["guardrails"]["passed"] is False


def test_pipeline_handles_agent_exception():
    with patch(
        "guardrails.validation.run_agent",
        side_effect=RuntimeError("failure"),
    ):
        result = run_pipeline("Question valide", "session-1")

    assert result["status"] == "error"
    assert "agent_execution_error" in result["guardrails"]["violations"]
