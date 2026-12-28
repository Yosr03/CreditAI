"""Deterministic policies for explicit grid and official rate requests."""

import re

from agent.assumptions import normalize_question
from agent.rate_policy import explicit_annual_rates
from agent.workflow import is_maximum_credit_request


def official_direct_rate_requested(question):
    text = normalize_question(question)

    if (
        "credit direct" not in text
        and "home_direct" not in text
    ):
        return False

    if "taux" not in text:
        return False

    rejects_synthetic = any(
        marker in text
        for marker in (
            "pas de taux synthetique",
            "sans taux synthetique",
            "aucun taux synthetique",
            "ni taux synthetique",
        )
    )

    if rejects_synthetic:
        return True

    without_non_official = re.sub(
        r"\bnon[- ]officiels?\b",
        "",
        text,
    )

    return bool(
        re.search(
            r"\btaux(?:\s+[\w-]+){0,4}\s+officiels?\b",
            without_non_official,
        )
    )


def explicit_grid_request(question, duration):
    text = normalize_question(question)

    if (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or duration <= 0
        or not is_maximum_credit_request(question)
        or explicit_annual_rates(question)
        or official_direct_rate_requested(question)
    ):
        return False

    if not (
        "credit direct" in text
        or "home_direct" in text
    ):
        return False

    if (
        "grille" not in text
        or "synthetique" not in text
    ):
        return False

    if any(
        marker in text
        for marker in (
            "sans utiliser",
            "ne pas utiliser",
            "pas de grille",
            "sans grille",
            "pas la grille",
            "pel",
            "epargne logement",
        )
    ):
        return False

    durations = {
        int(value) * (12 if unit.startswith("an") else 1)
        for value, unit in re.findall(
            r"\b(?:sur|pendant|duree de)\s+(\d+)\s+(mois|ans?)\b",
            text,
        )
    }

    return durations == {duration}


def candidate_lookup_attempted(traces, duration):
    for trace in traces:

        if trace.get("tool_name") != "get_credit_rates":
            continue

        arguments = trace.get("arguments", {})

        if (
            arguments.get("product_id") == "HOME_DIRECT"
            and arguments.get("duration_months") == duration
            and arguments.get("amount_tnd") is None
        ):
            return True

    return False


def official_rate_abstention(sources):
    return {
        "answer": (
            "Je ne dispose pas d'une source bancaire verifiee "
            "confirmant le taux nominal officiel actuellement "
            "applicable au Credit Direct de BH Bank. "
            "La grille pedagogique disponible ne permet pas "
            "d'etablir un taux officiel. "
            "Veuillez consulter une offre ou une grille tarifaire "
            "officielle et actualisee de la banque."
        ),
        "status": "abstained",
        "sources": sources,
        "stop_reason": "official_rate_not_verified",
    }
