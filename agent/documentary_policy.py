
"""Conservative routing of explicit banking-document requests."""

import re

from agent.assumptions import normalize_question


DOCUMENTARY_TOPICS = re.compile(
    r"\b(?:garanties?|hypotheques?|autofinancement|"
    r"conditions?|formalites?|justificatifs?|"
    r"documents?|renseign\w*|formulaires?|"
    r"beneficier|beneficiaires?|cumul\w*|"
    r"taeg|penalites?|retards?|"
    r"delais?|deblocage|debloquer|"
    r"assurances?|eligibilite|"
    r"regles?\s+d\s+endettement)\b"
)


CALCULATION = re.compile(
    r"\b(?:simule\w*|calcul\w*|recalcul\w*)\b"
)


DEBT_RULE = re.compile(
    r"\b(?:regles?|conditions?|plafond|taux)"
    r"(?:\s+bancaires?)?\s+d\s+endettement\b"
)


def documentary_route(question):
    """
    Return (kind, document reference), or None.

    A route selects a retrieval operation only.
    It does not establish factual answerability.
    """

    if not isinstance(question, str):
        return None

    text = normalize_question(question)
    text = re.sub(r"[^a-z0-9%]+", " ", text).strip()

    direct = (
        "credit direct" in text
        or "home direct" in text
    )

    savings = (
        "pel classique" in text
        or "epargne logement classique" in text
        or "home savings" in text
    )

    form = (
        "formulaire habitat" in text
        or "formulaire de credit habitat" in text
        or "demande de credit habitat" in text
    )

    # Do not select a single document when multiple products
    # are explicitly compared.
    if direct and savings:
        return None

    if form:
        reference = "Demande de Credit Habitat"
    elif direct:
        reference = "Le Credit Direct"
    elif savings:
        reference = "Le Credit d'Epargne Logement Classique"
    else:
        return None

    calculation = CALCULATION.search(text) is not None

    explicit_debt_rule = (
        DEBT_RULE.search(text) is not None
        and "capacite" in text
        and (direct or savings)
        and calculation
        and "suppos" not in text
        and "hypothetique" not in text
    )

    if explicit_debt_rule:
        return ("debt_prerequisite", reference)

    # Leave independent composite requests to the general
    # agent until their separate orchestration policy.
    if calculation or "grille synthetique" in text:
        return None
    # Do not discard a rate intent when the guarantees occur first.
    if (
        re.search(r"\btaux\b", text)
        and re.search(r"\bgaranties\b", text)
        and re.search(r"\bet\b", text)
    ):
        return None

    if re.search(r"\b(?:compare\w*|combiner)\b", text):
        return None

    if not DOCUMENTARY_TOPICS.search(text):
        return None

    return ("documentary", reference)


def is_pure_documentary_request(question):
    route = documentary_route(question)
    return route is not None and route[0] == "documentary"
