from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver

from agent.state import AgentState
from agent.settings import AgentSettings
from agent.llm_factory import create_tool_bound_llm

from agent.nodes import (
    make_llm_node,
    make_tools_node,
    finalize_node,
    FINAL_STATUSES,
)

from agent.finalizer import make_hybrid_finalize_node
from agent.fast_financial import try_fast_financial
from agent.documentary_grounding import try_documentary_finalization
from tools.registry import execute_tool


def build_graph(
    settings=None,
    model=None,
    executor=execute_tool,
    classifier=None,
    legacy_finalizer=False,
):

    settings = settings or AgentSettings.from_env()

    if model is None:
        model = create_tool_bound_llm(settings)

    builder = StateGraph(AgentState)

    builder.add_node(
        "llm",
        make_llm_node(
            model,
            settings,
            fast_conversation=not legacy_finalizer,
        ),
    )

    execute_tools = make_tools_node(settings, executor)

    def tools_with_fast_finalization(state):
        updates = execute_tools(state)

        if legacy_finalizer:
            return updates

        if updates.get("status") in FINAL_STATUSES:
            return updates

        traces = updates.get("tool_calls", [])

        from agent.synthetic_direct_policy import try_synthetic_direct_finalization
        completed = try_synthetic_direct_finalization(state, traces)
        if completed is None:
            from agent.sequential_policy import try_sequential_finalization
            completed = try_sequential_finalization(state, traces)
        if completed is None:
            from agent.parallel_policy import try_parallel_finalization
            completed = try_parallel_finalization(state, traces)
        if completed is None:
            from agent.memory_policy import try_memory_finalization
            completed = try_memory_finalization(state, traces)
        if completed is None:
            from agent.savings_policy import try_savings_finalization
            completed = try_savings_finalization(state, traces)
        if completed is None:
            from agent.direct_assumption_policy import try_direct_assumption_finalization
            completed = try_direct_assumption_finalization(state, traces)
        if completed is None:
            completed = try_documentary_finalization(state, traces)
        if completed is None:
            completed = try_fast_financial(state, traces)

        if completed is None:
            return updates

        return {
            **updates,
            **completed,
            "messages": (
                updates.get("messages", [])
                + completed.get("messages", [])
            ),
        }

    builder.add_node(
        "tools",
        tools_with_fast_finalization,
    )

    final_node = (
        finalize_node
        if legacy_finalizer
        else make_hybrid_finalize_node(settings, classifier)
    )

    builder.add_node("finalize", final_node)

    def after_llm(state):

        if state.get("status") in FINAL_STATUSES:
            return "finalize"

        last = state["messages"][-1]

        if last.invalid_tool_calls and not legacy_finalizer:
            return "finalize"

        if last.tool_calls:
            return "tools"

        return "finalize"

    def after_tools(state):

        if state.get("status") in FINAL_STATUSES:
            return "finalize"

        return "llm"

    builder.add_edge(START, "llm")

    builder.add_conditional_edges(
        "llm",
        after_llm,
        {
            "tools": "tools",
            "finalize": "finalize",
        },
    )

    builder.add_conditional_edges(
        "tools",
        after_tools,
        {
            "llm": "llm",
            "finalize": "finalize",
        },
    )

    builder.add_edge("finalize", END)

    return builder.compile(
        checkpointer=MemorySaver(),
    )
