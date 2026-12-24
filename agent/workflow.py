import math

from agent.assumptions import normalize_question


def is_maximum_credit_request(question):
    text = normalize_question(question)

    markers = (
        "montant maximal",
        "montant maximum",
        "capital maximal",
        "capital maximum",
        "emprunter au maximum",
        "maximum empruntable",
        "maximum principal",
        "maximum loan amount",
    )

    return any(marker in text for marker in markers)


def mentions_debt_capacity(question):
    text = normalize_question(question)

    return any(
        term in text
        for term in (
            "revenu",
            "salaire",
            "dettes",
            "endettement",
            "capacite",
            "income",
            "monthly debt",
            "debt capacity",
        )
    )


def get_available_payment(traces):
    debt_traces = [
        trace for trace in traces
        if trace.get("tool_name") == "calculate_debt_capacity"
    ]

    # Do not choose arbitrarily between multiple capacities.
    if len(debt_traces) != 1:
        return None

    result = debt_traces[0].get("result", {})

    if result.get("status") != "ok":
        return None

    payment = result.get("data", {}).get(
        "max_monthly_payment_tnd"
    )

    if (
        isinstance(payment, bool)
        or not isinstance(payment, (int, float))
        or not math.isfinite(payment)
        or payment < 0
    ):
        return None

    return payment
