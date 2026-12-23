import csv
import json

from decimal import Decimal, DecimalException
from pathlib import Path

from tools.common import to_decimal, money, response


PROJECT_ROOT = Path(__file__).resolve().parents[1]

SAVINGS_PATH = (
    PROJECT_ROOT
    / "data"
    / "structured"
    / "savings_plans.csv"
)

REQUIRED_COLUMNS = {
    "plan_id",
    "product_id",
    "savings_duration_months",
    "category",
    "min_monthly_savings_tnd",
    "min_total_savings_tnd",
    "normal_credit_tnd",
    "complementary_credit_tnd",
    "normal_annual_rate_pct",
    "complementary_annual_rate_pct",
    "max_repayment_months",
    "source_id",
    "is_synthetic",
}

MONEY_FIELDS = (
    "min_monthly_savings_tnd",
    "min_total_savings_tnd",
    "normal_credit_tnd",
    "complementary_credit_tnd",
)

RATE_FIELDS = (
    "normal_annual_rate_pct",
    "complementary_annual_rate_pct",
)


def parse_plan(row: dict) -> dict:
    """Validate a savings plan from the structured dataset."""

    plan_id = row["plan_id"].strip()
    product_id = row["product_id"].strip().upper()
    category = row["category"].strip().upper()
    source_id = row["source_id"].strip()

    if not all((plan_id, product_id, category, source_id)):
        raise ValueError("Missing plan identifier or source.")

    if product_id != "HOME_SAVINGS":
        raise ValueError("Unexpected savings product.")

    savings_duration = int(row["savings_duration_months"])
    repayment_duration = int(row["max_repayment_months"])

    if savings_duration <= 0 or repayment_duration <= 0:
        raise ValueError("Invalid plan duration.")

    synthetic = row["is_synthetic"].strip().lower()

    if synthetic not in {"true", "false", "1", "0"}:
        raise ValueError("Invalid synthetic flag.")

    plan = {
        "plan_id": plan_id,
        "product_id": product_id,
        "category": category,
        "savings_duration_months": savings_duration,
        "max_repayment_months": repayment_duration,
        "source_id": source_id,
        "is_synthetic": synthetic in {"true", "1"},
    }

    for field in MONEY_FIELDS:
        value = to_decimal(row[field], field)

        if value < 0:
            raise ValueError(f"Negative value: {field}")

        if value != value.quantize(Decimal("0.001")):
            raise ValueError(f"Invalid monetary precision: {field}")

        plan[field] = value

    for field in RATE_FIELDS:
        value = to_decimal(row[field], field)

        if value < 0:
            raise ValueError(f"Negative rate: {field}")

        plan[field] = value

    return plan


def load_plans() -> list:
    """Read and validate the production savings dataset."""

    with SAVINGS_PATH.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:

        reader = csv.DictReader(file)

        if not REQUIRED_COLUMNS.issubset(
            reader.fieldnames or []
        ):
            raise ValueError("Missing required savings columns.")

        plans = [parse_plan(row) for row in reader]

    if not plans:
        raise ValueError("Empty savings dataset.")

    ids = [plan["plan_id"] for plan in plans]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate plan identifiers.")

    combinations = [
        (
            plan["product_id"],
            plan["savings_duration_months"],
            plan["category"],
        )
        for plan in plans
    ]

    if len(combinations) != len(set(combinations)):
        raise ValueError("Ambiguous savings plan combinations.")

    return plans


def serialize_plan(plan: dict) -> dict:
    """Return JSON-compatible savings plan data."""

    result = dict(plan)

    for field in MONEY_FIELDS:
        result[field] = money(plan[field])

    for field in RATE_FIELDS:
        result[field] = float(plan[field])

    result["normal_product_id"] = "HOME_SAVINGS"

    result["complementary_product_id"] = (
        "HOME_SAVINGS_COMPLEMENTARY"
    )

    result["combined_listed_credit_tnd"] = money(
        plan["normal_credit_tnd"]
        + plan["complementary_credit_tnd"]
    )

    result["rate_effective_date"] = None

    return result


def plan_source(plan: dict) -> dict:
    """Provide structured provenance for each returned plan."""

    return {
        "source_id": plan["source_id"],
        "source_type": "structured",
        "title": "Savings plan dataset",
        "reference": plan["plan_id"],
        "page": None,
        "url": None,
        "is_synthetic": plan["is_synthetic"],
    }


def get_savings_plans(
    savings_duration_months: int | None = None,
    category: str | None = None,
    monthly_savings_tnd: float | None = None
) -> dict:
    """
    Retrieve housing savings plans and listed credit amounts.

    Use for HOME_SAVINGS and its complementary credit
    component, savings categories, monthly savings budgets,
    savings periods, and associated published interest rates.

    Savings duration is expressed in months and is different
    from the loan repayment duration.

    Monthly savings is a budget ceiling. Return plans whose
    minimum monthly savings do not exceed that budget.

    Omit filters to list all plans.

    Do not use to determine eligibility, approve a credit,
    calculate loan installments or calculate capitalized savings.

    The complementary component must not be assumed to be
    independently available.

    Use documentary search for eligibility conditions and
    the simulation tool for repayment calculations.
    """

    try:
        if savings_duration_months is not None:

            if (
                isinstance(savings_duration_months, bool)
                or not isinstance(savings_duration_months, int)
                or savings_duration_months <= 0
            ):
                raise ValueError(
                    "Savings duration must be a positive integer."
                )

        normalized_category = None

        if category is not None:

            if not isinstance(category, str):
                raise ValueError("Category must be text.")

            normalized_category = category.strip().upper()

            if not normalized_category:
                raise ValueError("Category cannot be empty.")

        budget = None

        if monthly_savings_tnd is not None:

            budget = to_decimal(
                monthly_savings_tnd,
                "monthly_savings_tnd"
            )

            if budget < 0:
                raise ValueError("Savings budget cannot be negative.")

            if budget != budget.quantize(Decimal("0.001")):
                raise ValueError(
                    "Savings budget supports at most 3 decimal places."
                )

    except (ValueError, DecimalException) as exc:

        return response("invalid_input", message=str(exc))

    try:
        plans = load_plans()

        selected = []

        for plan in plans:

            if (
                savings_duration_months is not None
                and plan["savings_duration_months"]
                != savings_duration_months
            ):
                continue

            if (
                normalized_category is not None
                and plan["category"] != normalized_category
            ):
                continue

            if (
                budget is not None
                and plan["min_monthly_savings_tnd"] > budget
            ):
                continue

            selected.append(plan)

        if not selected:

            return response(
                "not_found",
                message="No savings plan matches the filters."
            )

        selected.sort(
            key=lambda plan: (
                plan["savings_duration_months"],
                plan["min_monthly_savings_tnd"],
                plan["category"],
            )
        )

        result = response(
            status="ok",
            data={
                "product_id": "HOME_SAVINGS",
                "count": len(selected),
                "plans": [
                    serialize_plan(plan)
                    for plan in selected
                ],
                "is_synthetic": any(
                    plan["is_synthetic"]
                    for plan in selected
                ),
                "eligibility_confirmed": False,
                "complementary_independent_availability": None,
            },
            sources=[
                plan_source(plan)
                for plan in selected
            ],
            message=(
                "Listed savings plans retrieved. "
                "Credit eligibility is not established. "
                "Combined listed amounts are not approved financing. "
                "Independent complementary credit availability "
                "is not established. "
                "Rate effective date is not specified."
            ),
        )

        json.dumps(result, allow_nan=False)

        return result

    except FileNotFoundError:

        return response(
            "error",
            message="Savings plan dataset is not available."
        )

    except (
        ValueError,
        DecimalException,
        KeyError,
        TypeError,
        OverflowError,
        AttributeError
    ):

        return response(
            "error",
            message="Invalid or ambiguous savings plan dataset."
        )

    except OSError:

        return response(
            "error",
            message="Unable to read savings plan dataset."
        )
