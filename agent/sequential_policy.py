import re

from decimal import Decimal
from uuid import uuid4

from langchain_core.messages import AIMessage, HumanMessage

from agent.assumptions import normalize_question

from agent.debt_policy import (
    RULES,
    identify_product,
    find_verified_debt_rule,
)

from agent.fast_financial import (
    AMOUNT,
    parsed_number,
    equal,
    verified_calculation,
)

from agent.financial_response import format_tnd


DOCUMENTS = {
    "HOME_DIRECT": "Le Credit Direct",
    "HOME_SAVINGS": "Le Credit d'Epargne Logement Classique",
}


DEBT_REQUEST = re.compile(
    rf"mon (?:revenu|salaire) mensuel brut "
    rf"(?:est de|de) (?P<income>{AMOUNT}) tnd "
    rf"et mes (?:credits existants|dettes(?: mensuelles)?"
    rf"(?: existantes)?) "
    rf"(?:representent|sont de|de) (?P<debt>{AMOUNT}) tnd"
    r"(?: par mois)?[.,]\s*"
    r"(?:retrouve|recherche|verifie|consulte) "
    r"(?:d'abord )?la regle d'endettement "
    r"(?:du credit direct|du pel classique|"
    r"du credit d'epargne logement classique),?\s*"
    r"puis calcule ma capacite(?: mensuelle)?"
    r"(?: de remboursement)?"
)


def request_parameters(state):
    humans = [
        message for message in state.get("messages", [])
        if isinstance(message, HumanMessage)
    ]

    if len(humans) != 1:
        return None

    question = humans[0].content

    text = " ".join(normalize_question(question).split())
    text = text.rstrip(".?").strip()

    match = DEBT_REQUEST.fullmatch(text)

    if match is None:
        return None

    product = identify_product(question)

    if product not in DOCUMENTS:
        return None

    income = parsed_number(match.group("income"))
    debt = parsed_number(match.group("debt"))

    if income is None or debt is None:
        return None

    if income <= 0 or debt < 0:
        return None

    return {
        "question": question,
        "product": product,
        "reference": DOCUMENTS[product],
        "income": income,
        "debt": debt,
    }


def verified_ratio(question, traces):
    product = identify_product(question)

    if product not in RULES:
        return None

    rule = RULES[product]
    candidates = set()

    for trace in traces:
        if trace.get("tool_name") != "search_credit_documents":
            continue

        result = trace.get("result", {})

        if result.get("status") != "ok":
            continue

        passages = result.get("data", {}).get("passages", [])

        for passage in passages:
            if passage.get("chunk_id") != rule["chunk_id"]:
                continue

            text = normalize_question(passage.get("text", ""))

            for value in re.findall(rule["pattern"], text):
                ratio = Decimal(value.replace(",", ".")) / 100

                evidence = find_verified_debt_rule(
                    traces,
                    question,
                    float(ratio),
                )

                if evidence is not None:
                    candidates.add(ratio)

    if len(candidates) != 1:
        return None

    return next(iter(candidates))


def make_call(name, arguments):
    return {
        "messages": [
            AIMessage(
                content="",
                tool_calls=[{
                    "name": name,
                    "args": arguments,
                    "id": uuid4().hex,
                    "type": "tool_call",
                }],
            )
        ],
    }


def complete(answer, status, reason):
    return {
        "answer": answer,
        "status": status,
        "stop_reason": reason,
        "messages": [AIMessage(content=answer)],
    }


def try_sequential_plan(state, traces):
    params = request_parameters(state)

    if params is None:
        return None

    if not traces:
        return make_call(
            "search_credit_documents",
            {
                "query": (
                    "Quelle est la regle de capacite de "
                    "remboursement et d'endettement selon "
                    "le revenu brut ? " + params["reference"]
                ),
                "exact_reference": params["reference"],
            },
        )

    names = [trace.get("tool_name") for trace in traces]

    if names != ["search_credit_documents"]:
        return None

    if traces[0].get("result", {}).get("status") == "error":
        return complete(
            "La recherche documentaire a echoue.",
            "error",
            "documentary_lookup_failed",
        )

    ratio = verified_ratio(params["question"], traces)

    if ratio is None:
        return complete(
            "La regle d'endettement applicable n'a pas "
            "pu etre verifiee. Aucun calcul bancaire "
            "ne peut etre confirme.",
            "abstained",
            "documentary_rule_unverified",
        )

    return make_call(
        "calculate_debt_capacity",
        {
            "monthly_income_tnd": float(params["income"]),
            "existing_monthly_debt_tnd": float(params["debt"]),
            "max_debt_ratio": float(ratio),
        },
    )


def try_sequential_finalization(state, traces):
    params = request_parameters(state)

    if params is None:
        return None

    names = [trace.get("tool_name") for trace in traces]

    if names != [
        "search_credit_documents",
        "calculate_debt_capacity",
    ]:
        return None

    ratio = verified_ratio(params["question"], traces[:1])
    calculation = traces[1]

    if ratio is None or not verified_calculation(
        calculation, "CALC_DEBT_001"
    ):
        return complete(
            "Le calcul n'a pas pu etre verifie.",
            "abstained",
            "sequential_calculation_unverified",
        )

    arguments = calculation.get("arguments", {})
    data = calculation["result"]["data"]

    evidence = find_verified_debt_rule(
        traces[:1],
        params["question"],
        float(ratio),
    )

    if not (
        equal(arguments.get("monthly_income_tnd"), params["income"])
        and equal(
            arguments.get("existing_monthly_debt_tnd"),
            params["debt"],
        )
        and equal(arguments.get("max_debt_ratio"), ratio)
        and data.get("debt_ratio_origin") == "documentary_rule"
        and data.get("debt_rule_evidence") == evidence
    ):
        return complete(
            "Les parametres du calcul ne sont pas verifies.",
            "abstained",
            "sequential_calculation_mismatch",
        )

    ratio_pct = f"{ratio * 100:f}".rstrip("0").rstrip(".")

    # Avoid removing significant zeroes from an integer.
    ratio_pct = format(ratio * 100, "f")
    if "." in ratio_pct:
        ratio_pct = ratio_pct.rstrip("0").rstrip(".")

    answer = (
        f"Selon le document {params['reference']}, "
        f"le taux d'endettement documente est de "
        f"{ratio_pct} % du revenu brut.\n\n"
        "Capacite mensuelle de remboursement disponible : "
        + format_tnd(data["max_monthly_payment_tnd"])
        + ".\n"
        "Plafond des charges mensuelles : "
        + format_tnd(data["max_total_monthly_debt_tnd"])
        + ".\n"
        "Charges mensuelles existantes : "
        + format_tnd(data["existing_monthly_debt_tnd"])
        + ".\n\n"
        "Source documentaire : "
        + evidence["source_id"]
        + ". Ce calcul ne constitue pas une "
        "decision d'octroi de credit."
    )

    return complete(
        answer,
        "answered",
        "grounded_sequential_debt_response",
    )
