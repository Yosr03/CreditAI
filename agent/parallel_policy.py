import re

from uuid import uuid4
from langchain_core.messages import AIMessage, HumanMessage

from agent.assumptions import normalize_question
from agent.documentary_grounding import select_evidence

from agent.fast_financial import (
    AMOUNT,
    RATE,
    parsed_number,
    synthetic_rate_trace,
    simulation_matches,
)

from agent.rate_policy import band_contains, number
from agent.financial_response import format_tnd
from agent.sequential_policy import complete


RATE_REQUEST = re.compile(
    rf"(?:pour )?(?:un )?credit direct de "
    rf"(?P<amount>{AMOUNT}) tnd sur "
    rf"(?P<duration>\d+) mois,?\s*"
    r"(?:indique|donne|retrouve|recherche) "
    r"le taux de la grille synthetique(?: pedagogique)?"
)

# A rate without an explicit synthetic label must never be presented as official.
GENERAL_RATE_REQUEST = re.compile(
    rf"(?:(?:quel est|indique|donne|precise|retrouve) )?le taux"
    rf"(?: nominal)?(?P<official> officiel)?(?: du credit direct)? "
    rf"pour (?P<amount>{AMOUNT}) (?:dt|tnd) sur "
    r"(?P<duration>\d+) (?P<unit>ans?|mois)"
)


SIMULATION_REQUEST = re.compile(
    rf"(?:calcule|calculez|calculer) la mensualite "
    rf"d'un (?:pret|credit) de (?P<amount>{AMOUNT}) tnd "
    rf"sur (?P<duration>\d+) mois "
    rf"(?:avec un|au) taux annuel "
    rf"(?:suppose|hypothetique) de (?P<rate>{RATE})\s*%"
)

GUARANTEE_REQUEST = re.compile(
    r"(?:(?:quelles sont|indique|donne|precise) )?(?:les )?garanties(?: exigees| prevues)?"
    r"(?: par le document bancaire| du credit direct)?"
)

FORM_REQUEST = re.compile(
    r"(?:indique|donne|precise|retrouve)"
    r"(?: independamment)? les "
    r"(?:renseignements|informations) demandes "
    r"dans le formulaire (?:de credit )?habitat "
    r"(?:au sujet de|concernant) l'intervenant"
)


def parse_parallel(question):
    text = " ".join(normalize_question(question).split())
    text = text.rstrip(".?").strip()

    # The two independent intents can be expressed in either order.
    parts = re.split(r",?\s+et\s+", text)

    if len(parts) != 2:
        return None

    financial, documentary = parts
    if GUARANTEE_REQUEST.fullmatch(financial) or FORM_REQUEST.fullmatch(financial):
        financial, documentary = documentary, financial

    rate_match = RATE_REQUEST.fullmatch(financial)
    general_rate = GENERAL_RATE_REQUEST.fullmatch(financial)
    rate_kind = "synthetic" if rate_match else (
        "official" if general_rate and general_rate["official"] else "unspecified"
    )
    rate_match = rate_match or general_rate
    simulation_match = SIMULATION_REQUEST.fullmatch(financial)

    if (rate_match and GUARANTEE_REQUEST.fullmatch(documentary)
            and "credit direct" in text):
        values = rate_match.groupdict()
        kind = "rate"
        reference = "Le Credit Direct"
        source = "SRC001"

        query = (
            "Quelles sont les garanties du Credit Direct ?"
        )

    elif simulation_match and FORM_REQUEST.fullmatch(documentary):
        values = simulation_match.groupdict()
        kind = "simulation"
        reference = "Demande de Credit Habitat"
        source = "SRC005"

        query = (
            "Quelles informations le formulaire habitat "
            "demande-t-il au sujet de l'intervenant ?"
        )

    else:
        return None

    amount = parsed_number(values["amount"])
    duration = int(values["duration"])
    if (values.get("unit") or "").startswith("an"):
        duration *= 12

    if amount is None or amount <= 0 or duration <= 0:
        return None

    if kind == "simulation":
        rate = parsed_number(values["rate"])

        if rate is None or rate < 0:
            return None

        tool = "simulate_credit"

        args = {
            "amount_tnd": float(amount),
            "duration_months": duration,
            "annual_nominal_rate_pct": float(rate),
        }

    else:
        tool = "get_credit_rates"

        args = {
            "product_id": "HOME_DIRECT",
            "amount_tnd": float(amount),
            "duration_months": duration,
        }

    return {
        "kind": kind,
        "rate_kind": rate_kind,
        "values": values,
        "amount": amount,
        "duration": duration,
        "tool": tool,
        "arguments": args,
        "reference": reference,
        "source_id": source,
        "query": query,
    }


def plan_from_state(state):
    humans = [
        message for message in state.get("messages", [])
        if isinstance(message, HumanMessage)
    ]

    if len(humans) != 1:
        return None

    return parse_parallel(humans[0].content)


def try_parallel_plan(state, traces):
    if traces:
        return None

    plan = plan_from_state(state)

    if plan is None:
        return None

    calls = [
        {
            "name": plan["tool"],
            "args": plan["arguments"],
            "id": uuid4().hex,
            "type": "tool_call",
        },
        {
            "name": "search_credit_documents",
            "args": {
                "query": plan["query"],
                "exact_reference": plan["reference"],
            },
            "id": uuid4().hex,
            "type": "tool_call",
        },
    ]

    return {
        "messages": [
            AIMessage(content="", tool_calls=calls)
        ],
    }


def documentary_evidence(plan, trace):
    result = trace.get("result", {})

    if result.get("status") != "ok":
        return []

    if (
        trace.get("arguments", {}).get("exact_reference")
        != plan["reference"]
    ):
        return []

    data = result.get("data", {})

    if data.get("retrieval_mode") != "exact_reference":
        return []

    sources = result.get("sources", [])

    if not sources or not all(
        source.get("source_id") == plan["source_id"]
        and source.get("source_type") == "document"
        and source.get("is_synthetic") is False
        for source in sources
    ):
        return []

    passages = [
        passage for passage in data.get("passages", [])
        if passage.get("source_id") == plan["source_id"]
        and isinstance(passage.get("text"), str)
    ]

    if plan["kind"] == "rate":
        return select_evidence("guarantees", passages)

    selected = []

    for passage in passages:
        original = passage["text"]

        text = normalize_question(original)

        if all(
            marker in text
            for marker in (
                "intervenant",
                "identite",
                "professionnel",
                "revenus",
            )
        ):
            if original not in selected:
                selected.append(original)

    return selected


def incomplete():
    return complete(
        "Les deux parties de la demande n'ont pas pu "
        "etre verifiees integralement. Aucun resultat "
        "complet ne peut etre confirme.",
        "abstained",
        "parallel_evidence_incomplete",
    )


def try_parallel_finalization(state, traces):
    plan = plan_from_state(state)

    if plan is None:
        return None

    expected = {plan["tool"], "search_credit_documents"}

    if len(traces) != 2:
        return None

    if {trace.get("tool_name") for trace in traces} != expected:
        return None

    by_name = {
        trace["tool_name"]: trace
        for trace in traces
    }

    finance = by_name[plan["tool"]]
    documents = by_name["search_credit_documents"]

    evidence = documentary_evidence(plan, documents)

    if not evidence:
        return incomplete()

    try:
        if plan["kind"] == "rate":
            if not synthetic_rate_trace(
                finance,
                plan["duration"],
                plan["amount"],
            ):
                return incomplete()

            band = finance["result"]["data"]["rate_bands"][0]

            if not band_contains(band, plan["amount"]):
                return incomplete()

            minimum = number(band.get("min_duration_months"))
            maximum = number(band.get("max_duration_months"))
            rate = number(band.get("annual_nominal_rate_pct"))

            if minimum is None or maximum is None or rate is None:
                return incomplete()

            if not minimum <= plan["duration"] <= maximum:
                return incomplete()

            if rate < 0:
                return incomplete()

            if plan["rate_kind"] == "official":
                answer = (
                    "1. Le taux bancaire officiel actuel ne peut pas etre "
                    "confirme par les sources disponibles. La grille est "
                    "synthetique et ne permet pas d'etablir un taux officiel."
                )
            else:
                answer = (
                    "1. Taux de la grille synthetique pedagogique : "
                    f"{rate} %. Ce taux n'est pas un taux bancaire officiel."
                )
                if plan["rate_kind"] == "unspecified":
                    answer = (
                        "1. Le taux bancaire officiel actuel n'est pas confirme. "
                        "A titre indicatif uniquement, taux de la grille synthetique "
                        f"pedagogique : {rate} %. Ce taux n'est pas officiel."
                    )

        else:
            if not simulation_matches(finance, plan["values"]):
                return incomplete()

            data = finance["result"]["data"]

            answer = (
                "1. Mensualite simulee : "
                + format_tnd(data["monthly_payment_tnd"])
                + ". Montant simule : "
                + format_tnd(data["amount_tnd"])
                + ". Duree : "
                + str(data["duration_months"])
                + " mois. Taux annuel suppose : "
                + str(data["annual_nominal_rate_pct"])
                + " %. Frais et assurances exclus. "
                "Cette simulation ne constitue pas un accord bancaire."
            )

        answer += (
            "\n\n2. Selon le document "
            + plan["reference"]
            + " :\n\n"
            + "\n\n".join(evidence)
            + "\n\nSource documentaire : "
            + plan["source_id"]
            + "."
        )

        return complete(
            answer,
            "abstained" if plan["kind"] == "rate" and plan["rate_kind"] == "official" else "answered",
            "grounded_parallel_response",
        )

    except (KeyError, ValueError, TypeError, ArithmeticError):
        return incomplete()
