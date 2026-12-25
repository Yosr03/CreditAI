"""Backend HTTP de CreditAI."""

import logging
from threading import Lock

from fastapi import FastAPI, HTTPException
from pydantic import ValidationError

from api.schemas import (
    ChatRequest,
    ChatResponse,
    HealthResponse,
)

logger = logging.getLogger(__name__)

# Sérialisation temporaire des exécutions sur le modèle local.
agent_lock = Lock()


app = FastAPI(
    title="CreditAI API",
    description=(
        "API académique de crédit immobilier. "
        "Backend Agentic RAG local. "
        "Pipeline central avec Guardrails et NeMo."
    ),
    version="1.0.0",
)


def run_backend(question: str, thread_id: str) -> dict:
    """Execute the existing guarded pipeline."""
    from guardrails.validation import run_pipeline

    return run_pipeline(question, thread_id)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Vérifie la disponibilité du serveur HTTP."""
    return HealthResponse()


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Exécute une demande utilisateur via l'agent CreditAI."""

    try:
        with agent_lock:
            result = run_backend(
                request.question,
                request.thread_id,
            )

        if not isinstance(result, dict):
            raise TypeError("Invalid backend result")

        response = ChatResponse.model_validate({
            **result,
            "backend_mode": "guarded_pipeline",
            "guardrails_active": True,
        })

        # The pipeline intentionally removes unsafe thread identifiers.
        if (
            response.thread_id == ""
            and not response.guardrails.passed
            and response.status == "error"
            and any(
                item in response.guardrails.violations
                for item in (
                    "invalid_thread_id",
                    "thread_id_too_long",
                    "unsafe_thread_id_characters",
                    "credential_like_thread_id",
                )
            )
        ):
            raise HTTPException(
                status_code=422,
                detail="Identifiant de conversation invalide.",
            )

        if response.thread_id != request.thread_id:
            raise ValueError("Thread identifier mismatch")

        if not response.guardrails.passed:
            if response.status not in (
                "refused",
                "error",
                "needs_clarification",
            ):
                raise ValueError("Inconsistent guardrail status")

            if response.sources or response.tool_calls:
                raise ValueError("Unexpected rejected response payload")

        return response

    except HTTPException:
        raise

    except (ValidationError, TypeError, ValueError):
        logger.error("Contrat backend invalide")

        raise HTTPException(
            status_code=502,
            detail="Réponse invalide du moteur CreditAI.",
        ) from None

    except Exception:
        logger.error("Erreur technique CreditAI")

        raise HTTPException(
            status_code=503,
            detail="Le moteur CreditAI est temporairement indisponible.",
        ) from None


from api.finance import router as finance_router

app.include_router(finance_router)


from api.catalog import router as catalog_router

app.include_router(catalog_router)
