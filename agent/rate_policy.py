import re

from decimal import Decimal, InvalidOperation

from agent.assumptions import normalize_question


ANNUAL_RATE_PATTERNS = (
    r"\btaux\s+(?:d[' ]interet\s+)?"
    r"(?:annuel(?:\s+nominal)?\s+)?"
    r"(?:suppose|hypothetique)\s+(?:de|a)\s*"
    r"(\d+(?:[.,]\d+)?)\s*%",

    r"\ben supposant\s+(?:un\s+)?"
    r"taux\s+(?:d[' ]interet\s+)?"
    r"(?:annuel(?:\s+nominal)?\s+)?"
    r"(?:de|a)\s*"
    r"(\d+(?:[.,]\d+)?)\s*%",
)


def number(value):
    if isinstance(value, bool) or value is None:
        return None

    try:
        result = Decimal(str(value))

        if not result.is_finite():
            return None

        return result

    except (InvalidOperation, ValueError):
        return None


def explicit_annual_rates(question):
    text = normalize_question(question)

    return {
        Decimal(match.replace(",", "."))
        for pattern in ANNUAL_RATE_PATTERNS
        for match in re.findall(pattern, text)
    }


def band_contains(band, principal):
    amount = number(principal)
    lower = number(band.get("min_amount_tnd"))
    upper = number(band.get("max_amount_tnd"))

    if amount is None or lower is None or upper is None:
        return False

    return lower <= amount and (
        amount < upper
        or (
            amount == upper
            and band.get("upper_bound_inclusive") is True
        )
    )


def has_source(result, source_id, reference):
    return any(
        source.get("source_id") == source_id
        and source.get("reference") == reference
        for source in result.get("sources", [])
    )


def authorize_simulation_rate(question, arguments, traces):

    rate = number(arguments.get("annual_nominal_rate_pct"))
    duration = arguments.get("duration_months")
    principal = arguments.get("amount_tnd")
    target = arguments.get("target_monthly_payment_tnd")

    if rate is None or rate < 0:
        return None

    if (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or duration <= 0
    ):
        return None

    if (principal is None) == (target is None):
        return None

    explicit_rates = explicit_annual_rates(question)

    if explicit_rates:

        if len(explicit_rates) != 1 or rate not in explicit_rates:
            return None

        return {
            "origin": "user_assumption",
            "references": [],
        }

    text = normalize_question(question)

    is_pel = (
        re.search(r"\bpel\b", text) is not None
        or "epargne logement" in text
        or "home_savings" in text
    )

    # A PEL component must be explicitly identifiable.
    if is_pel:

        normal = "normal" in text
        complementary = "complementaire" in text

        if normal == complementary or principal is None:
            return None

        component = (
            "complementary" if complementary else "normal"
        )

        references = set()

        for trace in traces:

            if trace.get("tool_name") != "get_savings_plans":
                continue

            result = trace.get("result", {})

            if result.get("status") != "ok":
                continue

            for plan in result.get("data", {}).get("plans", []):

                if plan.get("product_id") != "HOME_SAVINGS":
                    continue

                if number(plan.get(
                    component + "_annual_rate_pct"
                )) != rate:
                    continue

                if number(plan.get(
                    component + "_credit_tnd"
                )) != number(principal):
                    continue

                limit = number(plan.get("max_repayment_months"))

                if limit is None or duration > limit:
                    continue

                if not has_source(
                    result,
                    plan.get("source_id"),
                    plan.get("plan_id"),
                ):
                    continue

                references.add(plan["plan_id"])

        if references:
            return {
                "origin": "documented_savings_plan",
                "references": sorted(references),
            }

        return None

    bands = []

    for trace in traces:

        if trace.get("tool_name") != "get_credit_rates":
            continue

        result = trace.get("result", {})
        data = result.get("data", {})

        if (
            result.get("status") != "ok"
            or data.get("product_id") != "HOME_DIRECT"
            or data.get("duration_months") != duration
        ):
            continue

        for band in data.get("rate_bands", []):

            if band.get("product_id") != "HOME_DIRECT":
                continue

            if band.get("is_synthetic") is not True:
                continue

            if number(band.get("annual_nominal_rate_pct")) != rate:
                continue

            minimum = number(band.get("min_duration_months"))
            maximum = number(band.get("max_duration_months"))

            if (
                minimum is None
                or maximum is None
                or not minimum <= duration <= maximum
            ):
                continue

            if (
                principal is not None
                and not band_contains(band, principal)
            ):
                continue

            if not has_source(
                result,
                band.get("source_id"),
                band.get("rate_id"),
            ):
                continue

            bands.append(band)

    if not bands:
        return None

    return {
        "origin": "synthetic_rate_grid",
        "bands": bands,
    }


def apply_rate_provenance(result, authorization):

    if result.get("status") != "ok":
        return result

    data = dict(result.get("data", {}))
    origin = authorization["origin"]

    if origin == "synthetic_rate_grid":

        compatible = [
            band
            for band in authorization["bands"]
            if band_contains(band, data.get("amount_tnd"))
        ]

        if not compatible:
            return {
                "status": "needs_clarification",
                "data": {
                    "rejected_candidate_amount_tnd": data.get(
                        "amount_tnd"
                    ),
                },
                "sources": result.get("sources", []),
                "message": (
                    "rate_band_mismatch: calculated amount does not "
                    "belong to the selected rate band."
                ),
            }

        data["rate_references"] = sorted({
            band["rate_id"] for band in compatible
        })

    else:
        data["rate_references"] = authorization.get(
            "references", []
        )

    data["rate_origin"] = origin

    return {
        **result,
        "data": data,
    }
