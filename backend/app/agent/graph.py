"""Thin LangGraph single ReAct agent: one cyclic `StateGraph` (agent <-> tools).

Design (ADR-001): no router, no multi-agent swarm. The LLM decides which of the 3
orthogonal tools to call (possibly several per turn) and loops until it can answer.
Guardrails:
- SQL self-correction is bounded: after `max_sql_retries` failed SQL calls within a
  single user turn, further SQL calls are short-circuited with an explicit error.
- Tool rounds per turn are bounded: after `max_tool_rounds`, the agent is forced to
  synthesize a final answer without tools (graceful instead of GraphRecursionError).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import (
    AIMessage,
    BaseMessage,
    HumanMessage,
    SystemMessage,
    ToolMessage,
)
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph

from backend.app.agent.tools import TOOL_QUERY_DATA

DEFAULT_MAX_SQL_RETRIES = 3
DEFAULT_MAX_TOOL_ROUNDS = 6
DEFAULT_RECURSION_LIMIT = 2 * DEFAULT_MAX_TOOL_ROUNDS + 4

SQL_RETRY_LIMIT_ERROR = "SQL_RETRY_LIMIT_REACHED"
FORCE_SYNTHESIS_INSTRUCTION = (
    "Batas langkah alat untuk pertanyaan ini telah tercapai. Jangan memanggil alat lagi. "
    "Susun jawaban akhir HANYA berdasarkan hasil alat yang sudah ada, dan sebutkan "
    "keterbatasan bila ada informasi yang belum terverifikasi."
)


class AgentState(MessagesState):
    """Conversation state persisted per `thread_id` by the checkpointer."""


def _current_turn_messages(messages: Sequence[BaseMessage]) -> list[BaseMessage]:
    """Return messages after the most recent HumanMessage (the active user turn)."""
    for idx in range(len(messages) - 1, -1, -1):
        if isinstance(messages[idx], HumanMessage):
            return list(messages[idx + 1 :])
    return list(messages)


def count_failed_sql_calls(messages: Sequence[BaseMessage]) -> int:
    """Count failed `query_operational_data` ToolMessages within the current turn."""
    failed = 0
    for msg in _current_turn_messages(messages):
        if isinstance(msg, ToolMessage) and msg.name == TOOL_QUERY_DATA:
            artifact = msg.artifact if isinstance(msg.artifact, dict) else {}
            if msg.status == "error" or artifact.get("ok") is False:
                failed += 1
    return failed


def count_tool_rounds(messages: Sequence[BaseMessage]) -> int:
    """Count AI tool-calling rounds within the current turn."""
    return sum(
        1
        for msg in _current_turn_messages(messages)
        if isinstance(msg, AIMessage) and msg.tool_calls
    )


def build_agent_graph(
    llm: BaseChatModel,
    tools: Sequence[BaseTool],
    system_prompt: str,
    checkpointer: BaseCheckpointSaver | None = None,
    max_sql_retries: int = DEFAULT_MAX_SQL_RETRIES,
    max_tool_rounds: int = DEFAULT_MAX_TOOL_ROUNDS,
    fallback_llms: Sequence[BaseChatModel] = (),
) -> CompiledStateGraph:
    """Compile the single cyclic ReAct `StateGraph` (agent <-> tools)."""
    tools_by_name: dict[str, BaseTool] = {t.name: t for t in tools}
    plain_candidates: list[BaseChatModel] = [llm, *fallback_llms]
    bound_candidates = [candidate.bind_tools(list(tools)) for candidate in plain_candidates]
    system_message = SystemMessage(content=system_prompt)

    def _invoke_with_fallback(candidates: Sequence[Any], prompt_messages: list[BaseMessage]) -> Any:
        last_exc: Exception | None = None
        for candidate in candidates:
            try:
                return candidate.invoke(prompt_messages)
            except Exception as exc:  # noqa: BLE001 - fall back to backup model on provider/rate errors
                last_exc = exc
        assert last_exc is not None
        raise last_exc

    def agent_node(state: AgentState) -> dict[str, Any]:
        messages = list(state["messages"])
        if count_tool_rounds(messages) >= max_tool_rounds:
            response = _invoke_with_fallback(
                plain_candidates,
                [system_message, *messages, SystemMessage(content=FORCE_SYNTHESIS_INSTRUCTION)],
            )
            if isinstance(response, AIMessage) and response.tool_calls:
                response = AIMessage(content=str(response.content or ""), id=response.id)
        else:
            response = _invoke_with_fallback(bound_candidates, [system_message, *messages])
        return {"messages": [response]}

    def tools_node(state: AgentState) -> dict[str, Any]:
        messages = list(state["messages"])
        last = messages[-1]
        assert isinstance(last, AIMessage)
        failed_sql = count_failed_sql_calls(messages)
        outputs: list[ToolMessage] = []

        for call in last.tool_calls:
            name = call["name"]
            call_id = call["id"] or ""
            tool = tools_by_name.get(name)
            if tool is None:
                outputs.append(
                    ToolMessage(
                        content=f'{{"status": "error", "error": "Alat tidak dikenal: {name}"}}',
                        tool_call_id=call_id,
                        name=name,
                        status="error",
                        artifact={"tool": name, "ok": False, "error": "unknown_tool"},
                    )
                )
                continue

            if name == TOOL_QUERY_DATA and failed_sql >= max_sql_retries:
                outputs.append(
                    ToolMessage(
                        content=(
                            f'{{"status": "error", "error": "{SQL_RETRY_LIMIT_ERROR}", '
                            f'"hint": "Batas {max_sql_retries} percobaan SQL gagal tercapai. '
                            'Jangan memanggil SQL lagi; jelaskan keterbatasan kepada pengguna."}'
                        ),
                        tool_call_id=call_id,
                        name=name,
                        status="error",
                        artifact={
                            "tool": name,
                            "ok": False,
                            "error": SQL_RETRY_LIMIT_ERROR,
                            "blocked": True,
                        },
                    )
                )
                continue

            try:
                result = tool.invoke({**call, "type": "tool_call"})
                assert isinstance(result, ToolMessage)
                result.name = name
                outputs.append(result)
                if name == TOOL_QUERY_DATA and isinstance(result.artifact, dict):
                    if result.artifact.get("ok") is False:
                        failed_sql += 1
            except Exception as exc:  # noqa: BLE001 - surfaced to LLM for self-correction
                outputs.append(
                    ToolMessage(
                        content=f'{{"status": "error", "error": "Argumen alat tidak valid: {exc}"}}',
                        tool_call_id=call_id,
                        name=name,
                        status="error",
                        artifact={"tool": name, "ok": False, "error": str(exc)},
                    )
                )
                if name == TOOL_QUERY_DATA:
                    failed_sql += 1

        return {"messages": outputs}

    def route_after_agent(state: AgentState) -> str:
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return END

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent_node)
    graph.add_node("tools", tools_node)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route_after_agent, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    return graph.compile(checkpointer=checkpointer)


def thread_config(thread_id: str, recursion_limit: int = DEFAULT_RECURSION_LIMIT) -> dict[str, Any]:
    """Build the LangGraph invoke/stream config for a conversation thread."""
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": recursion_limit}
