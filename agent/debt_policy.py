import re

from decimal import Decimal, InvalidOperation

from agent.assumptions import normalize_question


RULES = {
    "HOME_DIRECT": {
        "source_id": "SRC001",
        "document_id": "SRC001-S01",
        "chunk_id": "SRC001-S01-C001",
        "product_marker": "credit direct",
        "pattern": (
            r"capacite de remboursement qui est fixee a\s*"
            r"(\d+(?:[.,]\d+)?)\s*%\s*de votre revenu brut"
        ),
    },
    "HOME_SAVINGS": {
        "source_id": "SRC002",
        "document_id": "SRC002-S06",
        "chunk_id": "SRC002-S06-C001",
        "product_marker": "pel classique",
        "pattern": (
            r"dans la limite de\s*"
            r"(\d+(?:[.,]\d+)?)\s*%\s*de votre revenu brut"
        ),
    },
}


def identify_product(question):

    text = normalize_question(question)

    direct = (
        "credit direct" in text
        or "home_direct" in text
    )

    savings = (
        "pel classique" in text
        or "epargne logement classique" in text
        or "home_savings" in text
    )

    if direct == savings:
        return None

    return "HOME_DIRECT" if direct else "HOME_SAVINGS"


def has_explicit_gross_income(question):

    text = normalize_question(question)

    if re.search(
        r"\b(?:revenu|salaire)(?:\s+mensuel)?\s+net\b",
        text,
    ):
        return False

    return re.search(
        r"\b(?:revenu|salaire)(?:\s+mensuel)?\s+brut\b",
        text,
    ) is not None


def decimal_number(value):

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None

    try:
        result = Decimal(str(value))

        return result if result.is_finite() else None

    except (InvalidOperation, ValueError):
        return None


def find_verified_debt_rule(previous_traces, question, requested_ratio):

    product = identify_product(question)

    if product is None:
        return None

    if not has_explicit_gross_income(question):
        return None

    ratio = decimal_number(requested_ratio)

    if ratio is None or not Decimal("0") < ratio <= Decimal("1"):
        return None

    rule = RULES[product]
    observed = []

    for trace in previous_traces:

        if trace.get("tool_name") != "search_credit_documents":
            continue

        result = trace.get("result", {})

        if result.get("status") != "ok":
            continue

        authentic_sources = [
            source
            for source in result.get("sources", [])
            if source.get("source_id") == rule["source_id"]
            and source.get("source_type") == "document"
            and source.get("is_synthetic") is False
        ]

        if not authentic_sources:
            continue

        passages = result.get("data", {}).get("passages", [])

        for passage in passages:

            if (
                passage.get("source_id") != rule["source_id"]
                or passage.get("document_id") != rule["document_id"]
                or passage.get("chunk_id") != rule["chunk_id"]
            ):
                continue

            text = normalize_question(passage.get("text"))

            if (
                rule["product_marker"] not in text
                or "intervenant" not in text
            ):
                continue

            matches = re.findall(rule["pattern"], text)

            for value in matches:

                documented_ratio = (
                    Decimal(value.replace(",", "."))
                    / Decimal("100")
                )

                observed.append(documented_ratio)

    if set(observed) != {ratio}:
        return None

    return {
        "product_id": product,
        "source_id": rule["source_id"],
        "document_id": rule["document_id"],
        "chunk_id": rule["chunk_id"],
        "max_debt_ratio": float(ratio),
        "income_basis": "gross",
        "verification_method": "targeted_documentary_rule",
    }
