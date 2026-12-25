"""Contrats publics de l'API CreditAI."""

from typing import Any, Literal
from uuid import uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    field_validator,
    model_validator,
)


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


RailStatus = Literal[
    "passed",
    "blocked",
    "error",
    "not_run",
]


class NemoReport(BaseModel):
    input: RailStatus
    output: RailStatus


class GuardrailsReport(BaseModel):
    passed: StrictBool
    violations: list[str]
    nemo: NemoReport

    @model_validator(mode="after")
    def validate_consistency(self):
        if self.passed:
            if self.violations:
                raise ValueError("Unexpected guardrail violations")

            if self.nemo.input != "passed":
                raise ValueError("NeMo input not validated")

            if self.nemo.output != "passed":
                raise ValueError("NeMo output not validated")

        elif not self.violations:
            raise ValueError("Missing guardrail failure reason")

        return self


class ChatResponse(BaseModel):
    """Réponse structurée destinée au frontend."""

    answer: str
    status: AgentStatus
    sources: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]

    llm_calls: int = Field(ge=0)
    latency_ms: float = Field(ge=0)
    thread_id: str

    backend_mode: Literal["guarded_pipeline"] = "guarded_pipeline"
    guardrails_active: Literal[True] = True
    guardrails: GuardrailsReport


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "CreditAI"
    backend_mode: Literal["guarded_pipeline"] = "guarded_pipeline"
    guardrails_active: Literal[True] = True
