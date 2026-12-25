from agent.finalizer import finalize_response

from tests.test_debt_assumptions import execute_debt_node

from tests.test_sequential_workflow import (
    QUESTION,
    run_node,
    debt_call,
    simulation_call,
)

from tests.test_rate_policy import run_node as run_rate_node
from tests.test_rate_policy import sim


DEBT_QUESTION = (
    "En supposant un taux d'endettement de 40 %, "
    "calcule ma capacite mensuelle de remboursement."
)


def test_debt_answer_uses_real_calculated_values():

    trace = execute_debt_node(DEBT_QUESTION)

    result = finalize_response(
        "Votre capacite est de 1500 TND.",
        "answered",
        [trace],
        question=DEBT_QUESTION,
    )

    assert result["status"] == "answered"
    assert "800,000 TND" in result["answer"]
    assert "1 000,000 TND" in result["answer"]
    assert "1500 TND" not in result["answer"]
    assert "hypothese" in result["answer"]


def test_inverse_answer_does_not_claim_bank_authorization():

    traces = run_node([
        debt_call(),
        simulation_call(),
    ])

    result = finalize_response(
        "Vous etes autorise a emprunter 100000 TND.",
        "answered",
        traces,
        question=QUESTION,
    )

    assert result["status"] == "answered"
    assert "78 874,727 TND" in result["answer"]
    assert "800,000 TND" in result["answer"]
    assert "100000 TND" not in result["answer"]
    assert "non un taux bancaire officiel" in result["answer"]


def test_financial_claim_without_tool_is_blocked():

    result = finalize_response(
        "Le montant de votre credit est calcule.",
        "answered",
        [],
        question=DEBT_QUESTION,
    )

    assert result["status"] == "error"

    assert (
        result["stop_reason"]
        == "required_financial_result_missing"
    )


def test_capacity_alone_does_not_answer_maximum_request():

    traces = run_node([debt_call()])

    result = finalize_response(
        "Vous pouvez emprunter 100000 TND.",
        "answered",
        traces,
        question=QUESTION,
    )

    assert result["status"] == "error"
    assert "100000 TND" not in result["answer"]


def test_documentary_only_question_is_preserved():

    result = finalize_response(
        "La duree maximale est de 20 ans.",
        "answered",
        [],
        question="Quelle est la duree maximale du Credit Direct ?",
    )

    assert result["answer"] == "La duree maximale est de 20 ans."


def test_direct_simulation_uses_actual_monthly_payment():

    question = (
        "Simule 80000 TND sur 180 mois "
        "au taux annuel suppose de 9 %."
    )

    traces = run_rate_node(
        question,
        [sim(rate=9)],
    )

    result = finalize_response(
        "La mensualite est de 500 TND.",
        "answered",
        traces,
        question=question,
    )

    assert result["status"] == "answered"
    assert "811,413 TND" in result["answer"]
    assert "500 TND" not in result["answer"]
