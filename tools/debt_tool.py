from decimal import Decimal, DecimalException, ROUND_DOWN

from tools.common import (
    to_decimal,
    money,
    response,
    calculation_source,
)


def calculate_debt_capacity(
    monthly_income_tnd: float,
    existing_monthly_debt_tnd: float,
    max_debt_ratio: float
) -> dict:
    """
    Calculate the available monthly credit payment.

    Use when income, existing monthly debts and the applicable
    maximum debt ratio are known.

    Do not use to determine the authorized debt ratio.
    Retrieve that rule from the documentary corpus first.

    The ratio is a decimal: 0.40 means 40 percent.
    """
    try:
        income = to_decimal(
            monthly_income_tnd, "monthly_income_tnd"
        )

        debt = to_decimal(
            existing_monthly_debt_tnd,
            "existing_monthly_debt_tnd"
        )

        ratio = to_decimal(
            max_debt_ratio, "max_debt_ratio"
        )

        if income <= 0:
            raise ValueError("Monthly income must be positive.")

        if debt < 0:
            raise ValueError("Existing debt cannot be negative.")

        if not Decimal("0") < ratio <= Decimal("1"):
            raise ValueError(
                "Debt ratio must be greater than 0 and at most 1."
            )

        maximum_total_debt = income * ratio

        available_payment = max(
            Decimal("0"),
            maximum_total_debt - debt
        )

        current_ratio = debt / income

        return response(
            status="ok",
            data={
                "monthly_income_tnd": money(income),
                "existing_monthly_debt_tnd": money(debt),
                "max_debt_ratio": float(ratio),
                "current_debt_ratio": float(
                    current_ratio.quantize(Decimal("0.000001"))
                ),
                "max_total_monthly_debt_tnd": money(
                    maximum_total_debt,
                    ROUND_DOWN
                ),
                "max_monthly_payment_tnd": money(
                    available_payment,
                    ROUND_DOWN
                ),
                "has_available_capacity": available_payment >= Decimal("0.001"),
            },
            sources=[
                calculation_source(
                    "CALC_DEBT_001",
                    "Debt capacity calculation",
                    "max(0, income * debt_ratio - existing_debt)"
                )
            ],
            message="Debt capacity calculated successfully."
        )

    except ValueError as exc:
        return response("invalid_input", message=str(exc))

    except (DecimalException, OverflowError):
        return response(
            "invalid_input",
            message="Numeric input exceeds supported precision."
        )

    except Exception:
        return response(
            "error",
            message="Debt capacity calculation failed."
        )
