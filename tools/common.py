from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, ROUND_DOWN

MONEY_PRECISION = Decimal("0.001")


def to_decimal(value, field: str) -> Decimal:
    """Validate and convert a numeric input."""
    if isinstance(value, bool):
        raise ValueError(f"{field} must be numeric.")

    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError(f"{field} must be numeric.")

    if not result.is_finite():
        raise ValueError(f"{field} must be finite.")

    return result


def money(value: Decimal, rounding=ROUND_HALF_UP) -> float:
    """Convert a monetary value to three decimal places."""
    return float(value.quantize(MONEY_PRECISION, rounding=rounding))


def response(
    status: str,
    data: dict | None = None,
    sources: list | None = None,
    message: str = ""
) -> dict:
    """Build a standardized tool response."""
    return {
        "status": status,
        "data": data if data is not None else {},
        "sources": sources if sources is not None else [],
        "message": message,
    }


def calculation_source(source_id: str, title: str, formula: str) -> dict:
    """Describe a deterministic calculation."""
    return {
        "source_id": source_id,
        "source_type": "calculation",
        "title": title,
        "reference": formula,
        "page": None,
        "url": None,
        "is_synthetic": False,
    }
