import re

from decimal import Decimal, ROUND_DOWN, localcontext

from agent.assumptions import normalize_question
from agent.rate_policy import number, has_source
from tools.simulation_tool import annuity_factor


MILLIME = Decimal("0.001")


def user_payment_matches(question, target):

    text = normalize_question(question)

    values = re.findall(
        r"\bmensualite(?:\s+maximale)?\s+(?:de|a)\s*"
        r"([\d ]+(?:[.,]\d+)?)\s*(?:tnd|dt)\b",
        text,
    )

    candidates = {
        Decimal(value.replace(" ", "").replace(",", "."))
        for value in values
    }

    return len(candidates) == 1 and number(target) in candidates


def get_complete_grid(traces, duration):

    for trace in reversed(traces):

        if trace.get("tool_name") != "get_credit_rates":
            continue

        result = trace.get("result", {})
        data = result.get("data", {})

        if (
            result.get("status") != "ok"
            or data.get("mode") != "candidate_rates"
            or data.get("product_id") != "HOME_DIRECT"
            or data.get("duration_months") != duration
            or data.get("amount_tnd") is not None
        ):
            continue

        bands = data.get("rate_bands", [])

        if not isinstance(bands, list) or not bands:
            return None

        checked = []
        seen = set()

        for band in bands:

            rate_id = band.get("rate_id")
            lower = number(band.get("min_amount_tnd"))
            upper = number(band.get("max_amount_tnd"))
            rate = number(band.get("annual_nominal_rate_pct"))
            dmin = number(band.get("min_duration_months"))
            dmax = number(band.get("max_duration_months"))
            inclusive = band.get("upper_bound_inclusive")

            if (
                not rate_id
                or rate_id in seen
                or band.get("product_id") != "HOME_DIRECT"
                or band.get("is_synthetic") is not True
                or not isinstance(inclusive, bool)
                or None in (lower, upper, rate, dmin, dmax)
                or lower <= 0
                or upper <= lower
                or rate < 0
                or lower != lower.quantize(MILLIME)
                or upper != upper.quantize(MILLIME)
                or not dmin <= duration <= dmax
                or not has_source(
                    result,
                    band.get("source_id"),
                    rate_id,
                )
            ):
                return None

            seen.add(rate_id)
            checked.append(band)

        checked.sort(
            key=lambda band: number(band["min_amount_tnd"])
        )

        for previous, current in zip(
            checked, checked[1:]
        ):
            upper = number(previous["max_amount_tnd"])
            lower = number(current["min_amount_tnd"])

            if (
                upper > lower
                or (
                    upper == lower
                    and previous["upper_bound_inclusive"]
                )
            ):
                return None

        return checked

    return None


def optimize_credit_grid(traces, duration, target):

    if (
        isinstance(duration, bool)
        or not isinstance(duration, int)
        or duration <= 0
    ):
        return None, "rate_grid_required"

    payment = number(target)

    if payment is None or payment < 0:
        return None, "capacity_required"

    bands = get_complete_grid(traces, duration)

    if bands is None:
        return None, "rate_grid_required"

    candidates = []
    feasible = []

    with localcontext() as ctx:

        ctx.prec = 50

        for band in bands:

            rate = number(band["annual_nominal_rate_pct"])
            lower = number(band["min_amount_tnd"])
            upper = number(band["max_amount_tnd"])

            factor = annuity_factor(duration, rate)

            theoretical = (
                payment * factor
            ).quantize(
                MILLIME,
                rounding=ROUND_DOWN,
            )

            ceiling = upper

            if band["upper_bound_inclusive"] is False:
                ceiling -= MILLIME

            principal = min(theoretical, ceiling)

            candidate = {
                "rate_id": band["rate_id"],
                "annual_nominal_rate_pct": float(rate),
                "theoretical_amount_tnd": float(theoretical),
                "feasible_amount_tnd": None,
            }

            if principal >= lower and principal > 0:

                candidate["feasible_amount_tnd"] = float(principal)
                candidate["status"] = "feasible"

                feasible.append(
                    (principal, rate, band["rate_id"])
                )

            else:
                candidate["status"] = "below_band_minimum"

            candidates.append(candidate)

    if not feasible:
        return None, "rate_grid_no_feasible"

    principal, rate, rate_id = max(
        feasible,
        key=lambda row: (row[0], -row[1]),
    )

    return {
        "complete": True,
        "method": "all_returned_grid_bands",
        "product_id": "HOME_DIRECT",
        "selected_rate_id": rate_id,
        "selected_amount_tnd": float(principal),
        "selected_rate_pct": float(rate),
        "monthly_payment_ceiling_tnd": float(payment),
        "duration_months": duration,
        "bands_evaluated": len(candidates),
        "candidates": candidates,
        "is_synthetic": True,
    }, None


def attach_grid_result(result, selection):

    if result.get("status") != "ok":
        return result

    data = dict(result.get("data", {}))

    amount = number(data.get("amount_tnd"))
    rate = number(data.get("annual_nominal_rate_pct"))
    monthly = number(data.get("monthly_payment_tnd"))

    if (
        amount != number(selection["selected_amount_tnd"])
        or rate != number(selection["selected_rate_pct"])
        or data.get("duration_months") != selection["duration_months"]
        or monthly is None
        or monthly > number(
            selection["monthly_payment_ceiling_tnd"]
        )
    ):
        return {
            "status": "error",
            "data": {},
            "sources": [],
            "message": "Grid result failed numerical verification.",
        }

    data["grid_optimization"] = selection

    return {
        **result,
        "data": data,
    }
