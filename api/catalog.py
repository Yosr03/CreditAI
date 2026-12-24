"""Catalogue bancaire et recherche documentaire directe."""

import csv
from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from tools.document_tool import search_credit_documents


ROOT = Path(__file__).resolve().parents[1]

router = APIRouter(
    prefix="/api",
    tags=["Catalogue et documents"],
)


def read_csv(relative_path: str) -> list[dict]:
    path = ROOT / relative_path

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as file:
        return list(csv.DictReader(file))


class DocumentSearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(
        min_length=1,
        max_length=4000,
    )

    exact_reference: str | None = Field(
        default=None,
        max_length=500,
    )

    @field_validator("query")
    @classmethod
    def validate_query(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("La recherche ne doit pas être vide.")

        return value


@router.get("/catalog")
def catalog() -> dict:
    try:
        rates = read_csv(
            "data/structured/credit_rates.csv"
        )

        plans = read_csv(
            "data/structured/savings_plans.csv"
        )

        sources = read_csv(
            "data/sources_manifest.csv"
        )

    except (OSError, csv.Error):
        raise HTTPException(
            status_code=503,
            detail="Catalogue bancaire indisponible.",
        ) from None

    return {
        "status": "ok",
        "bank": "BH Bank",
        "credit_rates": rates,
        "savings_plans": plans,
        "sources": sources,
        "limitations": [
            "Les taux synthétiques sont pédagogiques.",
            "Les données collectées ne constituent pas une offre actuelle.",
            "Les conditions d'accès varient selon le produit.",
        ],
    }


@router.post("/documents/search")
def search(request: DocumentSearchRequest) -> dict:
    return search_credit_documents(
        query=request.query,
        exact_reference=request.exact_reference,
    )
