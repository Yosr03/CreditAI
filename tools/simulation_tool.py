from decimal import (
    Decimal,
    DecimalException,
    ROUND_DOWN,
    localcontext,
)

from tools.common import (
    to_decimal,
    money,
    response,
    calculation_source,
)


def annuity_factor(duration_months, annual_rate):
    # Shared numerical kernel.
    # The caller controls decimal precision and validates inputs.

    r = annual_rate / Decimal("1200")

    if r == 0:
        return Decimal(duration_months)

    return (
        Decimal("1")
        - (Decimal("1") + r) ** (-duration_months)
    ) / r


def simulate_credit(
    duration_months: int,
    annual_nominal_rate_pct: float,
    amount_tnd: float | None = None,
    target_monthly_payment_tnd: float | None = None
) -> dict:
    """
    Calculate a fixed-rate amortizing credit simulation.

    Direct mode:
        Provide amount_tnd to calculate the monthly payment.

    Inverse mode:
        Provide target_monthly_payment_tnd to calculate capital.

    Exactly one of these two inputs must be provided.

    Use only when the annual nominal interest rate is known.
    Do not use to determine the applicable bank interest rate,
    eligibility, debt ratio, fees or insurance.
    """
    try:
        if (
            isinstance(duration_months, bool)
            or not isinstance(duration_months, int)
            or duration_months <= 0
        ):
            raise ValueError(
                "Duration must be a positive integer in months."
            )

        if (
            (amount_tnd is None)
            == (target_monthly_payment_tnd is None)
        ):
            raise ValueError(
                "Provide exactly one amount or target payment."
            )

        annual_rate = to_decimal(
            annual_nominal_rate_pct,
            "annual_nominal_rate_pct"
        )

        if annual_rate < 0:
            raise ValueError("Interest rate cannot be negative.")

        with localcontext() as ctx:
            ctx.prec = 50

            n = duration_months
            factor = annuity_factor(n, annual_rate)

            if amount_tnd is not None:
                mode = "direct"

                principal = to_decimal(
                    amount_tnd, "amount_tnd"
                )

                if principal <= 0:
                    raise ValueError(
                        "Loan amount must be positive."
                    )

                if principal != principal.quantize(Decimal("0.001")):
                    raise ValueError(
                        "Loan amount supports at most 3 decimal places."
                    )

            else:
                mode = "inverse"

                target = to_decimal(
                    target_monthly_payment_tnd,
                    "target_monthly_payment_tnd"
                )

                if target < 0:
                    raise ValueError(
                        "Target monthly payment cannot be negative."
                    )

                principal = (target * factor).quantize(
                    Decimal("0.001"),
                    rounding=ROUND_DOWN
                )

            monthly_payment = principal / factor
            total_repayment = monthly_payment * n
            total_interest = total_repayment - principal

            return response(
                status="ok",
                data={
                    "mode": mode,
                    "amount_tnd": money(principal),
                    "monthly_payment_tnd": money(monthly_payment),
                    "duration_months": n,
                    "annual_nominal_rate_pct": float(annual_rate),
                    "total_repayment_tnd": money(total_repayment),
                    "total_interest_tnd": money(total_interest),
                    "fees_included": False,
                    "insurance_included": False,
                },
                sources=[
                    calculation_source(
                        "CALC_SIM_001",
                        "Fixed-rate amortization",
                        "M = P / factor; P = M * factor"
                    )
                ],
                message=(
                    "Simulation completed. "
                    "Fees and insurance are excluded."
                )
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
            message="Credit simulation failed."
        )
