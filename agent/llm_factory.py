from langchain_ollama import ChatOllama

from agent.settings import AgentSettings
from tools.registry import get_tool_schemas


def create_llm(
    settings: AgentSettings | None = None
) -> ChatOllama:
    """Create the configurable local Ollama model."""

    settings = settings or AgentSettings.from_env()

    return ChatOllama(
        model=settings.model,
        base_url=settings.base_url,
        temperature=settings.temperature,
        num_ctx=settings.num_ctx,
        num_predict=settings.num_predict,
        client_kwargs={
            "timeout": settings.request_timeout_seconds,
        },
    )


def create_tool_bound_llm(
    settings: AgentSettings | None = None
):
    """Bind the five shared CreditAI tool schemas."""

    llm = create_llm(settings)

    return llm.bind_tools(
        get_tool_schemas()
    )
