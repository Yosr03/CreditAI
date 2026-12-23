import time

from functools import lru_cache

from langchain_core.messages import HumanMessage

from agent.settings import AgentSettings
from agent.graph import build_graph


@lru_cache(maxsize=1)
def get_runtime():

    settings = AgentSettings.from_env()

    return settings, build_graph(settings)


def make_result(
    thread_id,
    start,
    answer,
    status,
    sources=None,
    tool_calls=None,
    llm_calls=0,
):

    return {
        "answer": answer,
        "status": status,
        "sources": sources or [],
        "tool_calls": tool_calls or [],
        "llm_calls": llm_calls,
        "latency_ms": round(
            (time.perf_counter() - start) * 1000,
            3,
        ),
        "thread_id": thread_id,
    }


def run_agent(question: str, thread_id: str) -> dict:
    """Public interface for CreditAI and the guardrail pipeline."""

    start = time.perf_counter()

    if not isinstance(thread_id, str) or not thread_id.strip():

        return make_result(
            "",
            start,
            "Identifiant de conversation invalide.",
            "error",
        )

    if not isinstance(question, str) or not question.strip():

        return make_result(
            thread_id,
            start,
            "Veuillez preciser votre question.",
            "needs_clarification",
        )

    try:

        settings, graph = get_runtime()

        config = {
            "configurable": {
                "thread_id": thread_id,
            },
            "recursion_limit": 2 * settings.max_llm_calls + 5,
        }

        state = graph.invoke(
            {
                "messages": [
                    HumanMessage(content=question.strip())
                ],
                "sources": [],
                "tool_calls": [],
                "llm_calls": 0,
                "status": "running",
                "answer": "",
                "stop_reason": "",
            },
            config=config,
        )

        return make_result(
            thread_id,
            start,
            state["answer"],
            state["status"],
            state.get("sources", []),
            state.get("tool_calls", []),
            state.get("llm_calls", 0),
        )

    except Exception:

        return make_result(
            thread_id,
            start,
            "Une erreur a interrompu le traitement.",
            "error",
        )
