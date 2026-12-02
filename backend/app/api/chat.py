"""FastAPI chat streaming (SSE) and conversation thread history routes."""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from langchain_core.messages import (
    AIMessage,
    AIMessageChunk,
    BaseMessage,
    HumanMessage,
    ToolMessage,
)

from backend.app.agent.graph import thread_config
from backend.app.agent.runtime import LLMNotConfiguredError, LLMProvider
from backend.app.agent.tools import TOOL_GENERATE_CHART, TOOL_QUERY_DATA, TOOL_SEARCH_DOCS
from backend.app.api.deps import AppContainer, get_container
from backend.app.api.schemas import (
    ChartPayload,
    ChatStreamRequest,
    DocCitationPayload,
    SQLTracePayload,
    ThreadHistoryResponse,
    ThreadListResponse,
    ThreadMessageItem,
    ThreadSummaryItem,
    format_sse_event,
)

router = APIRouter(prefix="/api", tags=["chat"])
ContainerDep = Annotated[AppContainer, Depends(get_container)]

_TOOL_STEP_LABELS = {
    TOOL_QUERY_DATA: "Menjalankan query analitik transaksi...",
    TOOL_SEARCH_DOCS: "Mencari dokumen operasional & SOP terkait...",
    TOOL_GENERATE_CHART: "Menyiapkan visualisasi grafik...",
}


def _artifact_to_sse(artifact: dict[str, Any]) -> tuple[str, dict[str, Any]] | None:
    """Convert a `ToolMessage.artifact` dictionary into a typed SSE `(event, data)` pair."""
    tool_name = artifact.get("tool")
    if tool_name == TOOL_QUERY_DATA:
        return (
            "sql_trace",
            {
                "purpose": str(artifact.get("purpose", "")),
                "sql": str(artifact.get("sql", "")),
                "columns": list(artifact.get("columns") or []),
                "rows": list(artifact.get("rows") or []),
                "row_count": int(artifact.get("row_count", 0)),
                "truncated": bool(artifact.get("truncated", False)),
                "execution_ms": float(artifact.get("execution_ms", 0.0)),
                "ok": bool(artifact.get("ok", False)),
                "error": artifact.get("error"),
            },
        )
    if tool_name == TOOL_SEARCH_DOCS:
        return (
            "doc_citation",
            {
                "query": str(artifact.get("query", "")),
                "citations": list(artifact.get("citations") or []),
            },
        )
    if tool_name == TOOL_GENERATE_CHART and artifact.get("ok") and artifact.get("chart"):
        return ("chart", dict(artifact["chart"]))
    return None


def _iter_chat_sse(
    container: AppContainer,
    message: str,
    thread_id: str,
    provider: LLMProvider | None = None,
) -> Iterator[str]:
    """Stream LangGraph agent execution as typed Server-Sent Events."""
    started = time.perf_counter()
    yield format_sse_event(
        "step",
        {"status": "running", "label": "Menganalisis pertanyaan dan menyusun rencana..."},
    )

    try:
        runtime = container.get_runtime(provider=provider)
    except LLMNotConfiguredError as exc:
        yield format_sse_event("error", {"code": "LLM_NOT_CONFIGURED", "message": str(exc)})
        return
    except Exception as exc:  # noqa: BLE001
        yield format_sse_event("error", {"code": "RUNTIME_INIT_ERROR", "message": str(exc)})
        return

    emitted_tokens = False
    # Buffer initial chunks of each agent step so LLM tool-call preambles
    # (e.g. "Saya akan menghitung...") are discarded once tool_call_chunks arrive.
    preamble_buffer: list[str] = []
    preamble_chars = 0
    streaming_unlocked = False
    suppress_current_agent_step = False
    _PREAMBLE_HOLD_CHARS = 180

    def _reset_step_buffer() -> None:
        nonlocal preamble_chars, streaming_unlocked, suppress_current_agent_step
        preamble_buffer.clear()
        preamble_chars = 0
        streaming_unlocked = False
        suppress_current_agent_step = False

    try:
        stream = runtime.graph.stream(
            {"messages": [HumanMessage(content=message)]},
            config=thread_config(thread_id),
            stream_mode=["messages", "updates"],
        )
        for mode, chunk in stream:
            if mode == "messages":
                msg, metadata = chunk
                node_name = metadata.get("langgraph_node") if isinstance(metadata, dict) else None
                if node_name != "agent":
                    continue
                if isinstance(msg, AIMessageChunk | AIMessage):
                    has_tool_calls = bool(getattr(msg, "tool_calls", None)) or bool(
                        getattr(msg, "tool_call_chunks", None)
                    )
                    if has_tool_calls:
                        suppress_current_agent_step = True
                        preamble_buffer.clear()
                        preamble_chars = 0
                        continue
                    if suppress_current_agent_step:
                        continue
                    if isinstance(msg.content, str) and msg.content:
                        if streaming_unlocked:
                            emitted_tokens = True
                            yield format_sse_event("token", {"delta": msg.content})
                        else:
                            preamble_buffer.append(msg.content)
                            preamble_chars += len(msg.content)
                            if preamble_chars >= _PREAMBLE_HOLD_CHARS:
                                streaming_unlocked = True
                                emitted_tokens = True
                                yield format_sse_event(
                                    "token", {"delta": "".join(preamble_buffer)}
                                )
                                preamble_buffer.clear()
            elif mode == "updates" and isinstance(chunk, dict):
                agent_update = chunk.get("agent")
                if isinstance(agent_update, dict):
                    for msg in agent_update.get("messages", []):
                        if isinstance(msg, AIMessage) and msg.tool_calls:
                            _reset_step_buffer()
                            for call in msg.tool_calls:
                                label = _TOOL_STEP_LABELS.get(
                                    call.get("name", ""),
                                    f"Menjalankan alat {call.get('name', '')}...",
                                )
                                yield format_sse_event(
                                    "step",
                                    {"status": "running", "label": label},
                                )
                        elif isinstance(msg, AIMessage) and not msg.tool_calls:
                            if preamble_buffer:
                                emitted_tokens = True
                                yield format_sse_event(
                                    "token", {"delta": "".join(preamble_buffer)}
                                )
                                preamble_buffer.clear()
                            elif (
                                not emitted_tokens
                                and isinstance(msg.content, str)
                                and msg.content
                            ):
                                emitted_tokens = True
                                yield format_sse_event("token", {"delta": msg.content})
                            _reset_step_buffer()

                tools_update = chunk.get("tools")
                if isinstance(tools_update, dict):
                    _reset_step_buffer()
                    for msg in tools_update.get("messages", []):
                        if isinstance(msg, ToolMessage) and isinstance(msg.artifact, dict):
                            sse_pair = _artifact_to_sse(msg.artifact)
                            if sse_pair is not None:
                                yield format_sse_event(sse_pair[0], sse_pair[1])

        elapsed_ms = round((time.perf_counter() - started) * 1000)
        yield format_sse_event("done", {"thread_id": thread_id, "turn_ms": elapsed_ms})
    except Exception as exc:  # noqa: BLE001
        yield format_sse_event("error", {"code": "AGENT_ERROR", "message": str(exc)})


def _reconstruct_thread_messages(raw_messages: list[BaseMessage]) -> list[ThreadMessageItem]:
    """Group persisted LangGraph messages into UI-ready user/assistant turns with evidence."""
    items: list[ThreadMessageItem] = []
    pending_sql: list[SQLTracePayload] = []
    pending_docs: list[DocCitationPayload] = []
    pending_charts: list[ChartPayload] = []

    for msg in raw_messages:
        if isinstance(msg, HumanMessage):
            pending_sql = []
            pending_docs = []
            pending_charts = []
            items.append(ThreadMessageItem(role="user", content=str(msg.content)))
        elif isinstance(msg, ToolMessage) and isinstance(msg.artifact, dict):
            sse_pair = _artifact_to_sse(msg.artifact)
            if sse_pair is None:
                continue
            event_type, payload = sse_pair
            if event_type == "sql_trace":
                pending_sql.append(SQLTracePayload.model_validate(payload))
            elif event_type == "doc_citation":
                pending_docs.append(DocCitationPayload.model_validate(payload))
            elif event_type == "chart":
                pending_charts.append(ChartPayload.model_validate(payload))
        elif isinstance(msg, AIMessage) and not msg.tool_calls:
            items.append(
                ThreadMessageItem(
                    role="assistant",
                    content=str(msg.content),
                    sql_traces=pending_sql,
                    doc_citations=pending_docs,
                    charts=pending_charts,
                )
            )
            pending_sql = []
            pending_docs = []
            pending_charts = []

    return items


@router.post("/chat/stream")
def stream_chat(request: ChatStreamRequest, container: ContainerDep) -> StreamingResponse:
    """Stream agent reasoning steps, evidence traces, charts, and answer tokens via SSE."""
    cleaned_message = request.message.strip()
    if not cleaned_message:
        raise HTTPException(status_code=422, detail="Pesan tidak boleh kosong.")

    thread_id = (request.thread_id or "").strip() or f"thread-{uuid.uuid4().hex[:12]}"
    return StreamingResponse(
        _iter_chat_sse(container, cleaned_message, thread_id, provider=request.provider),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/threads", response_model=ThreadListResponse)
def list_threads(container: ContainerDep) -> ThreadListResponse:
    """List persisted conversation threads for the workspace history sidebar."""
    try:
        runtime = container.get_runtime()
    except LLMNotConfiguredError:
        return ThreadListResponse(threads=[])

    summaries: list[ThreadSummaryItem] = []
    for tid in runtime.list_thread_ids():
        snapshot = runtime.graph.get_state(thread_config(tid))
        raw_messages = list(snapshot.values.get("messages", [])) if snapshot.values else []
        reconstructed = _reconstruct_thread_messages(raw_messages)
        if not reconstructed:
            continue
        first_user = next((m.content for m in reconstructed if m.role == "user"), tid)
        title = first_user[:72] + ("…" if len(first_user) > 72 else "")
        user_turn_count = sum(1 for m in reconstructed if m.role == "user")
        summaries.append(
            ThreadSummaryItem(
                thread_id=tid,
                title=title,
                message_count=user_turn_count,
            )
        )
    return ThreadListResponse(threads=summaries)


@router.get("/threads/{thread_id}", response_model=ThreadHistoryResponse)
def get_thread_history(thread_id: str, container: ContainerDep) -> ThreadHistoryResponse:
    """Return reconstructed conversation history and attached evidence for a thread."""
    try:
        runtime = container.get_runtime()
    except LLMNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    snapshot = runtime.graph.get_state(thread_config(thread_id))
    raw_messages = list(snapshot.values.get("messages", [])) if snapshot.values else []
    if not raw_messages:
        raise HTTPException(status_code=404, detail=f"Thread '{thread_id}' tidak ditemukan.")
    return ThreadHistoryResponse(
        thread_id=thread_id,
        messages=_reconstruct_thread_messages(raw_messages),
    )


@router.delete("/threads/{thread_id}")
def delete_thread(thread_id: str, container: ContainerDep) -> dict[str, str]:
    """Delete a persisted conversation thread and its checkpoint history."""
    try:
        runtime = container.get_runtime()
    except LLMNotConfiguredError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not runtime.delete_thread(thread_id):
        raise HTTPException(status_code=404, detail=f"Thread '{thread_id}' tidak ditemukan.")
    return {"status": "deleted", "thread_id": thread_id}
