import pytest

from agent.finalizer import finalize_response
from tests.test_e2e_policies import GRID_QUESTION, OFFICIAL_QUESTION

@pytest.mark.parametrize(
    "status",
    ["needs_clarification", "abstained", "error"],
)
def test_unverified_financial_draft_is_suppressed(status):

    result = finalize_response(
        "Votre capacite est de 6250 TND. "
        "Le montant maximal est de 12500 TND.",
        status,
        [],
        question=GRID_QUESTION,
    )

    assert result["status"] == status
    assert "6250" not in result["answer"]
    assert "12500" not in result["answer"]
    assert result["sources"] == []
    assert result["stop_reason"] == (
        "unverified_financial_draft_suppressed"
    )

def test_official_rate_abstention_is_preserved():

    result = finalize_response(
        "Le taux officiel est de 50 %.",
        "abstained",
        [],
        question=OFFICIAL_QUESTION,
    )

    assert result["status"] == "abstained"
    assert result["stop_reason"] == "official_rate_not_verified"
    assert "50 %" not in result["answer"]
