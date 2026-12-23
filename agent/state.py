from langgraph.graph import MessagesState


class AgentState(MessagesState):

    sources: list[dict]
    tool_calls: list[dict]
    llm_calls: int
    status: str
    answer: str
    stop_reason: str
