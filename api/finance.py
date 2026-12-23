"""Endpoints REST des outils financiers déterministes."""

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from tools.simulation_tool import simulate_credit
from tools.debt_tool import calculate_debt_capacity


router = APIRouter(
    prefix="/api/finance",
    tags=["Finance"],
)


class SimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount_tnd: float = Field(
        gt=0,
        allow_inf_nan=False,
        strict=True,
    )

    duration_months: int = Field(
        gt=0,
        strict=True,
    )

    annual_nominal_rate_pct: float = Field(
        ge=0,
        allow_inf_nan=False,
        strict=True,
    )


class DebtCapacityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    monthly_income_tnd: float = Field(
        gt=0,
        allow_inf_nan=False,
        strict=True,
    )

    existing_monthly_debt_tnd: float = Field(
        ge=0,
        allow_inf_nan=False,
        strict=True,
    )

    max_debt_ratio: float = Field(
        gt=0,
        le=1,
        allow_inf_nan=False,
        strict=True,
    )


@router.post("/simulate")
def simulate(request: SimulationRequest) -> dict:
    """Simule un crédit avec les hypothèses fournies."""

    return simulate_credit(
        amount_tnd=request.amount_tnd,
        duration_months=request.duration_months,
        annual_nominal_rate_pct=request.annual_nominal_rate_pct,
    )


@router.post("/debt-capacity")
def debt_capacity(request: DebtCapacityRequest) -> dict:
    """Calcule une capacité mensuelle de remboursement."""

    return calculate_debt_capacity(
        monthly_income_tnd=request.monthly_income_tnd,
        existing_monthly_debt_tnd=request.existing_monthly_debt_tnd,
        max_debt_ratio=request.max_debt_ratio,
    )
