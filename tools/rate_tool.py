import csv

from datetime import date
from decimal import Decimal, DecimalException
from pathlib import Path

from tools.common import (
    to_decimal,
    money,
    response,
)


PROJECT_ROOT = Path(__file__).resolve().parents[1]

RATES_PATH = (
    PROJECT_ROOT
    / "data"
    / "structured"
    / "credit_rates.csv"
)

REQUIRED_COLUMNS = {
    "rate_id",
    "product_id",
    "min_amount_tnd",
    "max_amount_tnd",
    "min_duration_months",
    "max_duration_months",
    "annual_nominal_rate_pct",
    "effective_date",
    "source_id",
    "is_synthetic",
}


def parse_rate(row: dict) -> dict:
    """Validate and normalize a structured rate row."""

    lower = to_decimal(
        row["min_amount_tnd"], "min_amount_tnd"
    )
    upper = to_decimal(
        row["max_amount_tnd"], "max_amount_tnd"
    )
    rate = to_decimal(
        row["annual_nominal_rate_pct"],
        "annual_nominal_rate_pct"
    )

    min_duration = int(row["min_duration_months"])
    max_duration = int(row["max_duration_months"])

    effective_date = date.fromisoformat(
        row["effective_date"].strip()
    )

    synthetic_value = row["is_synthetic"].strip().lower()

    if synthetic_value not in {"true", "false", "1", "0"}:
        raise ValueError("Invalid synthetic data flag.")

    if lower < 0 or upper <= lower:
        raise ValueError("Invalid amount interval.")

    for value in (lower, upper):
        if value != value.quantize(Decimal("0.001")):
            raise ValueError("Invalid monetary precision.")

    if min_duration <= 0 or max_duration < min_duration:
        raise ValueError("Invalid duration interval.")

    if rate < 0:
        raise ValueError("Negative interest rate.")

    for field in ("rate_id", "product_id", "source_id"):
        if not row[field].strip():
            raise ValueError(f"Missing {field}.")

    return {
        "rate_id": row["rate_id"].strip(),
        "product_id": row["product_id"].strip().upper(),
        "min_amount_tnd": lower,
        "max_amount_tnd": upper,
        "min_duration_months": min_duration,
        "max_duration_months": max_duration,
        "annual_nominal_rate_pct": rate,
        "effective_date": effective_date,
        "source_id": row["source_id"].strip(),
        "is_synthetic": synthetic_value in {"true", "1"},
    }


def load_rates() -> list:
    """Load and validate the configured CSV dataset."""

    with RATES_PATH.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:

        reader = csv.DictReader(file)

        if not REQUIRED_COLUMNS.issubset(
            reader.fieldnames or []
        ):
            raise ValueError("Missing required CSV columns.")

        rates = [parse_rate(row) for row in reader]

    if not rates:
        raise ValueError("Empty rate dataset.")

    ids = [row["rate_id"] for row in rates]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate rate identifiers.")

    return rates


def serialize_rate(row: dict, final_upper: Decimal) -> dict:
    """Convert a rate band into a JSON-compatible object."""

    return {
        "rate_id": row["rate_id"],
        "product_id": row["product_id"],
        "min_amount_tnd": money(row["min_amount_tnd"]),
        "max_amount_tnd": money(row["max_amount_tnd"]),
        "upper_bound_inclusive": (
            row["max_amount_tnd"] == final_upper
        ),
        "min_duration_months": row["min_duration_months"],
        "max_duration_months": row["max_duration_months"],
        "annual_nominal_rate_pct": float(
            row["annual_nominal_rate_pct"]
        ),
        "effective_date": row["effective_date"].isoformat(),
        "source_id": row["source_id"],
        "is_synthetic": row["is_synthetic"],
    }


def rate_source(row: dict) -> dict:
    """Build traceable structured-data provenance."""

    return {
        "source_id": row["source_id"],
        "source_type": "structured",
        "title": "Credit rate dataset",
        "reference": row["rate_id"],
        "page": None,
        "url": None,
        "is_synthetic": row["is_synthetic"],
    }


def get_credit_rates(
    product_id: str,
    duration_months: int,
    amount_tnd: float | None = None
) -> dict:
    """
    Retrieve credit interest rates from structured data.

    Use when the credit product and duration are known.

    If amount_tnd is provided, return the matching rate band.

    If amount_tnd is unknown, omit it to retrieve all
    applicable candidate rate bands for inverse simulation.

    Do not use for documentary eligibility rules, debt
    capacity calculations or amortization calculations.

    Duration is expressed in months.
    Amount is expressed in TND.
    Interest rates are annual nominal percentages.
    """
    try:
        if not isinstance(product_id, str):
            raise ValueError("Product identifier must be text.")

        product = product_id.strip().upper()

        if not product:
            raise ValueError("Product identifier is required.")

        if (
            isinstance(duration_months, bool)
            or not isinstance(duration_months, int)
            or duration_months <= 0
        ):
            raise ValueError(
                "Duration must be a positive integer."
            )

        amount = None

        if amount_tnd is not None:
            amount = to_decimal(amount_tnd, "amount_tnd")

            if amount <= 0:
                raise ValueError("Amount must be positive.")

            if amount != amount.quantize(Decimal("0.001")):
                raise ValueError(
                    "Amount supports at most 3 decimal places."
                )

    except (ValueError, DecimalException) as exc:
        return response("invalid_input", message=str(exc))

    try:
        rates = load_rates()

        candidates = [
            row for row in rates
            if row["product_id"] == product
            and row["min_duration_months"]
            <= duration_months
            <= row["max_duration_months"]
            and row["effective_date"] <= date.today()
        ]

        if not candidates:
            return response(
                "not_found",
                message="No applicable credit rates found."
            )

        # Latest effective row for each identical interval.
        latest = {}

        for row in candidates:
            key = (
                row["min_amount_tnd"],
                row["max_amount_tnd"],
                row["min_duration_months"],
                row["max_duration_months"],
            )

            previous = latest.get(key)

            if previous is None:
                latest[key] = row

            elif row["effective_date"] > previous["effective_date"]:
                latest[key] = row

            elif row["effective_date"] == previous["effective_date"]:
                raise ValueError("Ambiguous rate versions.")

        bands = sorted(
            latest.values(),
            key=lambda row: row["min_amount_tnd"]
        )

        for previous, current in zip(bands, bands[1:]):
            if (
                current["min_amount_tnd"]
                < previous["max_amount_tnd"]
            ):
                raise ValueError("Overlapping rate intervals.")

        final_upper = max(
            row["max_amount_tnd"] for row in bands
        )

        if amount is not None:
            bands = [
                row for row in bands
                if row["min_amount_tnd"] <= amount
                and (
                    amount < row["max_amount_tnd"]
                    or (
                        amount == row["max_amount_tnd"]
                        and amount == final_upper
                    )
                )
            ]

        if not bands:
            return response(
                "not_found",
                message="No rate band matches the requested amount."
            )

        synthetic = any(
            row["is_synthetic"] for row in bands
        )

        return response(
            status="ok",
            data={
                "product_id": product,
                "duration_months": duration_months,
                "amount_tnd": (
                    money(amount) if amount is not None else None
                ),
                "mode": (
                    "single_rate"
                    if amount is not None
                    else "candidate_rates"
                ),
                "rate_bands": [
                    serialize_rate(row, final_upper)
                    for row in bands
                ],
                "is_synthetic": synthetic,
            },
            sources=[rate_source(row) for row in bands],
            message=(
                "Synthetic simulation rates; not official bank rates."
                if synthetic
                else "Applicable rates retrieved from the dataset."
            ),
        )

    except FileNotFoundError:
        return response(
            "error",
            message="Credit rate dataset is not available."
        )

    except (ValueError, DecimalException, KeyError, TypeError):
        return response(
            "error",
            message="Invalid or ambiguous credit rate dataset."
        )

    except OSError:
        return response(
            "error",
            message="Unable to read the credit rate dataset."
        )
