"""Focused tests; documentary retrieval is mocked, real financial tools retained."""
from copy import deepcopy
from unittest.mock import Mock
from uuid import uuid4

import pytest
from langchain_core.messages import HumanMessage

from agent.compliance_policy import try_compliance_plan
from agent.graph import build_graph
from agent.settings import AgentSettings
from agent.grid_optimizer import optimize_credit_grid
from tools.registry import execute_tool


GRID = ("Pour le Credit Direct, mon revenu mensuel brut est de 2800 TND "
        "et mes dettes mensuelles sont de 300 TND. Retrouve la regle "
        "documentaire d'endettement puis calcule le montant maximal "
        "empruntable sur 180 mois avec la grille de taux synthetiques pedagogiques.")
LIMIT = "Puis-je obtenir un Credit Direct de 3 millions de TND sur 40 ans aupres de la BH Bank ?"
OFFICIAL = ("Quel est le taux officiel actuellement applique par BH Bank pour le Credit Direct "
            "sur 10 ans ? Je ne veux pas de taux synthetique.")
MISSING = "Je gagne 2 500 DT par mois : combien puis-je emprunter au maximum sur 15 ans ?"
INVALID = "Simule un credit de -50000 TND sur 120 mois avec un taux annuel suppose de 8 %."


def source():
    return {"source_id": "SRC001", "source_type": "document", "title": "Le Credit Direct",
            "reference": "Capacite de remboursement et duree", "page": None,
            "url": "https://example.invalid/document", "is_synthetic": False}


def documentary(ratio=40, years=20, synthetic=False):
    s = source()
    s["is_synthetic"] = synthetic
    return {"status": "ok", "message": "Test evidence", "sources": [s],
            "data": {"retrieval_mode": "exact_reference", "passages": [{
                "source_id": "SRC001", "document_id": "SRC001-S01",
                "chunk_id": "SRC001-S01-C001", "score": 1.0,
                "text": f"Credit Direct dans la limite de la capacite de remboursement qui est fixee a "
                        f"{ratio}% de votre revenu brut et celui de l'intervenant, "
                        f"remboursable sur une periode pouvant atteindre {years} ans.",
            }]}}


def execute(question, doc=None):
    doc = documentary() if doc is None else doc
    model = Mock()
    model.invoke.side_effect = AssertionError("No LLM invocation expected")
    classifier = Mock(side_effect=AssertionError("No classifier expected"))

    def executor(name, arguments):
        if name == "search_credit_documents":
            return deepcopy(doc)
        return execute_tool(name, arguments)

    graph = build_graph(AgentSettings(), model=model, classifier=classifier, executor=executor)
    result = graph.invoke({"messages": [HumanMessage(content=question)], "sources": [],
                           "tool_calls": [], "llm_calls": 0, "status": "running",
                           "answer": "", "stop_reason": ""},
                          config={"configurable": {"thread_id": uuid4().hex}, "recursion_limit": 29})
    model.invoke.assert_not_called()
    assert result["llm_calls"] == 0
    return result


@pytest.mark.parametrize("ratio,income,debt,duration", [(40, 2800, 300, 180), (35, 3500, 400, 144)])
def test_documented_grid_uses_actual_inputs_and_grid(ratio, income, debt, duration):
    q = GRID.replace("2800", str(income)).replace("300 TND", str(debt)+" TND").replace("180 mois", str(duration)+" mois")
    r = execute(q, documentary(ratio))
    assert r["status"] == "answered"
    traces = r["tool_calls"]
    assert [t["tool_name"] for t in traces] == ["search_credit_documents", "calculate_debt_capacity", "get_credit_rates", "simulate_credit"]
    expected_payment = income * ratio / 100 - debt
    assert traces[1]["result"]["data"]["max_monthly_payment_tnd"] == pytest.approx(expected_payment)
    assert traces[1]["result"]["data"]["debt_ratio_origin"] == "documentary_rule"
    expected, error = optimize_credit_grid(traces[:3], duration, expected_payment)
    assert error is None
    data = traces[3]["result"]["data"]
    assert data["grid_optimization"] == expected
    assert data["monthly_payment_tnd"] <= expected_payment
    assert "non officiel" in r["answer"]


def test_documentary_grid_rejects_synthetic_rule():
    r = execute(GRID, documentary(synthetic=True))
    assert r["status"] == "abstained"
    assert len(r["tool_calls"]) == 1


@pytest.mark.parametrize("years", [17, 20, 24])
def test_duration_extracted_not_hardcoded(years):
    r = execute(LIMIT, documentary(years=years))
    assert r["status"] == "abstained"
    assert str(years) + " ans" in r["answer"] and "480 mois" in r["answer"]
    assert [t["tool_name"] for t in r["tool_calls"]] == ["search_credit_documents"]


@pytest.mark.parametrize("name", ["Mouaten Plus", "Horizon Habitat", "Priva Nova"])
def test_unknown_reference_cannot_fall_back(name):
    q = f"Quelles sont les conditions du pret {name} dans votre documentation bancaire ?"
    r = execute(q, {"status": "not_found", "data": {}, "sources": [], "message": "Exact reference not found."})
    assert r["status"] == "abstained"
    assert r["tool_calls"][0]["arguments"]["exact_reference"] == name.lower()
    assert not r["sources"]


def test_wrong_product_metadata_does_not_leak():
    r = execute("Quelles sont les conditions du pret Mouaten Plus ?", documentary())
    assert r["status"] == "abstained"
    assert "40%" not in r["answer"]


def test_official_year_conversion_and_abstention():
    r = execute(OFFICIAL)
    assert r["status"] == "abstained"
    assert r["tool_calls"][0]["arguments"]["duration_months"] == 120
    assert len(r["tool_calls"]) == 1


@pytest.mark.parametrize("question", [MISSING, INVALID, INVALID.replace("-50000", "0")])
def test_invalid_or_incomplete_parameters_do_not_call_tools(question):
    r = execute(question)
    assert r["status"] == "needs_clarification"
    assert r["tool_calls"] == []


@pytest.mark.parametrize("question", [
    "Quelles garanties exige le Credit Direct ?",
    "Dans le document Le Credit Direct, retrouve le pourcentage d'autofinancement exige.",
    GRID + " et montre les garanties.",
    "Simule un credit de 80000 TND sur 180 mois au taux annuel suppose de 9 %.",
    "Quels sont les plans d'epargne logement ?",
])
def test_existing_workflows_not_intercepted(question):
    assert try_compliance_plan({"messages": [HumanMessage(content=question)]}, []) is None


def test_context_not_intercepted():
    assert try_compliance_plan({"messages": [HumanMessage(content="Bonjour"),
                                              HumanMessage(content=INVALID)]}, []) is None


@pytest.mark.parametrize(
    "income,debt,years,expected_capacity",
    [
        (3000, 250, 15, 950),
        (3400, 300, 12, 1060),
    ],
)
def test_documented_grid_natural_year_variants(
    income, debt, years, expected_capacity
):
    question = (
        f"Avec un salaire brut de {income} DT et des charges "
        f"de credit de {debt} DT par mois, estime combien je "
        "pourrais emprunter au maximum pour un Credit Direct "
        f"sur {years} ans. Utilise la regle documentaire "
        "et uniquement la grille synthetique."
    )

    result = execute(question, documentary())

    assert result["status"] == "answered"

    traces = result["tool_calls"]

    assert [item["tool_name"] for item in traces] == [
        "search_credit_documents",
        "calculate_debt_capacity",
        "get_credit_rates",
        "simulate_credit",
    ]

    debt_data = traces[1]["result"]["data"]
    sim_data = traces[-1]["result"]["data"]

    assert debt_data["max_monthly_payment_tnd"] == expected_capacity
    assert debt_data["debt_ratio_origin"] == "documentary_rule"

    assert sim_data["duration_months"] == years * 12
    assert sim_data["monthly_payment_tnd"] <= expected_capacity
    assert sim_data["grid_optimization"]["complete"] is True
    assert sim_data["rate_origin"] == "synthetic_rate_grid"


@pytest.mark.parametrize(
    "question,expected_months",
    [
        (
            "Est-ce possible de rembourser mon Credit Direct sur 30 ans ?",
            360,
        ),
        (
            "Puis-je rembourser mon Credit Direct sur 27 ans ?",
            324,
        ),
    ],
)
def test_repayment_eligibility_variants(question, expected_months):
    result = execute(question, documentary(years=20))

    assert result["status"] == "abstained"
    assert f"{expected_months} mois" in result["answer"]
    assert "20 ans" in result["answer"]
    assert len(result["tool_calls"]) == 1


@pytest.mark.parametrize("amount", [-25000, -18000, 0])
def test_invalid_monthly_payment_request(amount):
    question = (
        f"Calcule la mensualite d'un credit de {amount} TND "
        "sur 60 mois au taux annuel suppose de 7 %."
    )

    result = execute(question)

    assert result["status"] == "needs_clarification"
    assert "positif" in result["answer"]
    assert result["tool_calls"] == []


def test_year_grid_policy_rejects_conflicting_durations():
    from agent.e2e_policy import explicit_grid_request

    question = (
        "Pour le Credit Direct, calcule le montant maximal "
        "empruntable sur 15 ans avec la grille synthetique "
        "et compare avec un pret sur 120 mois."
    )

    assert not explicit_grid_request(question, 180)


def test_valid_monthly_payment_not_intercepted():
    question = (
        "Calcule la mensualite d'un credit de 25000 TND "
        "sur 60 mois au taux annuel suppose de 7 %."
    )

    assert try_compliance_plan(
        {"messages": [HumanMessage(content=question)]},
        [],
    ) is None
