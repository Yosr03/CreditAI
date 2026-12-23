"""Contrats publics de l'API CreditAI."""

from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator


AgentStatus = Literal[
    "answered",
    "abstained",
    "needs_clarification",
    "refused",
    "error",
]


class ChatRequest(BaseModel):
    """Question utilisateur et identifiant de conversation."""

    model_config = ConfigDict(extra="forbid")

    question: str = Field(
        min_length=1,
        max_length=4000,
    )

    thread_id: str = Field(
        default_factory=lambda: str(uuid4()),
        min_length=1,
        max_length=128,
    )

    @field_validator("question", "thread_id")
    @classmethod
    def validate_non_empty(cls, value: str) -> str:
        value = value.strip()

        if not value:
            raise ValueError("La valeur ne doit pas être vide.")

        return value


class ChatResponse(BaseModel):
    """Réponse structurée destinée au frontend."""

    answer: str
    status: AgentStatus
    sources: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]

    llm_calls: int = Field(ge=0)
    latency_ms: float = Field(ge=0)
    thread_id: str

    backend_mode: Literal["agent_direct"] = "agent_direct"
    guardrails_active: bool = False


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "CreditAI"
    backend_mode: str = "agent_direct"
    guardrails_active: bool = False
