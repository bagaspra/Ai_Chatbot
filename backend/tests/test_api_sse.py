"""Layer 2 tests (F06): SSE event contract, stream error termination, and thread history."""

from __future__ import annotations

import json
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from langchain_core.callbacks import CallbackManagerForLLMRun
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from backend.app.agent.runtime import create_agent_runtime
from backend.app.agent.tools import TOOL_GENERATE_CHART, TOOL_QUERY_DATA, TOOL_SEARCH_DOCS
from backend.app.core.config import Settings
from backend.app.main import create_app
from backend.tests.conftest import make_scripted_llm, tool_call

MONTHLY_SQL = (
    "SELECT strftime(tx_date, '%Y-%m') AS month, "
    "ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'FAILED') / COUNT(*), 2) AS failure_rate_pct "
    "FROM transactions WHERE tx_date >= DATE '2026-10-01' GROUP BY 1 ORDER BY 1"
)


def parse_sse_events(body: str) -> list[tuple[str, dict[str, Any]]]:
    """Parse raw `text/event-stream` text into `(event_name, json_payload)` pairs."""
    events: list[tuple[str, dict[str, Any]]] = []
    for raw_block in body.strip().split("\n\n"):
        if not raw_block.strip():
            continue
        event_name = "message"
        data_lines: list[str] = []
        for line in raw_block.splitlines():
            if line.startswith("event:"):
                event_name = line.split(":", 1)[1].strip()
            elif line.startswith("data:"):
                data_lines.append(line.split(":", 1)[1].strip())
        if data_lines:
            events.append((event_name, json.loads("\n".join(data_lines))))
    return events


def test_sse_stream_emits_typed_events_and_persists_thread(
    tmp_path: Path, seeded_duck_repo, seeded_qdrant_repo
) -> None:
    llm = make_scripted_llm(
        [
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(
                        TOOL_QUERY_DATA,
                        {"sql_query": MONTHLY_SQL, "analysis_goal": "Bandingkan Okt vs Nov"},
                        "s1",
                    ),
                    tool_call(
                        TOOL_SEARCH_DOCS,
                        {"query": "GW_TIMEOUT_504 Auto-Reversal", "top_k": 2},
                        "s2",
                    ),
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    tool_call(
                        TOOL_GENERATE_CHART,
                        {
                            "chart_type": "bar",
                            "title": "Failure Rate Okt vs Nov",
                            "x_key": "month",
                            "series": [{"key": "failure_rate_pct", "label": "Failure Rate (%)"}],
                            "data": [
                                {"month": "2026-10", "failure_rate_pct": 3.82},
                                {"month": "2026-11", "failure_rate_pct": 7.54},
                            ],
                        },
                        "s3",
                    )
                ],
            ),
            AIMessage(content="Tingkat kegagalan naik dari 3,82% menjadi 7,54%."),
        ]
    )
    settings = Settings(DEEPSEEK_API_KEY="", DATA_DIR=tmp_path)
    runtime = create_agent_runtime(
        settings,
        llm=llm,
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
        checkpoint_path=tmp_path / "ckpt.sqlite",
    )
    try:
        app = create_app(settings=settings, runtime=runtime)
        with TestClient(app) as client:
            resp = client.post(
                "/api/chat/stream",
                json={"message": "Bandingkan failure rate Okt vs Nov", "thread_id": "sse-t1"},
            )
            assert resp.status_code == 200
            assert "text/event-stream" in resp.headers["content-type"]

            events = parse_sse_events(resp.text)
            names = [name for name, _ in events]
            assert names[0] == "step"
            assert "sql_trace" in names
            assert "doc_citation" in names
            assert "chart" in names
            assert "token" in names
            assert names[-1] == "done"

            sql_event = next(data for name, data in events if name == "sql_trace")
            assert sql_event["ok"] is True
            assert sql_event["row_count"] == 2
            assert sql_event["columns"] == ["month", "failure_rate_pct"]

            doc_event = next(data for name, data in events if name == "doc_citation")
            assert len(doc_event["citations"]) >= 1
            assert doc_event["citations"][0]["source_file"]

            chart_event = next(data for name, data in events if name == "chart")
            assert chart_event["chart_type"] == "bar"
            assert len(chart_event["data"]) == 2

            tokens = "".join(data["delta"] for name, data in events if name == "token")
            assert "3,82%" in tokens and "7,54%" in tokens

            done_event = events[-1][1]
            assert done_event["thread_id"] == "sse-t1"
            assert isinstance(done_event["turn_ms"], int)

            # Thread history & list endpoints
            threads_resp = client.get("/api/threads")
            assert threads_resp.status_code == 200
            matched_thread = next(
                (t for t in threads_resp.json()["threads"] if t["thread_id"] == "sse-t1"),
                None,
            )
            assert matched_thread is not None
            assert matched_thread["message_count"] == 1

            hist_resp = client.get("/api/threads/sse-t1")
            assert hist_resp.status_code == 200
            hist = hist_resp.json()
            assert len(hist["messages"]) == 2
            assert hist["messages"][0]["role"] == "user"
            assistant_msg = hist["messages"][1]
            assert assistant_msg["role"] == "assistant"
            assert len(assistant_msg["sql_traces"]) == 1
            assert len(assistant_msg["doc_citations"]) == 1
            assert len(assistant_msg["charts"]) == 1

            missing_resp = client.get("/api/threads/does-not-exist")
            assert missing_resp.status_code == 404

            del_resp = client.delete("/api/threads/sse-t1")
            assert del_resp.status_code == 200
            assert del_resp.json()["status"] == "deleted"
            assert client.get("/api/threads/sse-t1").status_code == 404
            assert not any(
                t["thread_id"] == "sse-t1" for t in client.get("/api/threads").json()["threads"]
            )
            assert client.delete("/api/threads/sse-t1").status_code == 404
    finally:
        runtime.close()


def test_sse_stream_rejects_blank_message_and_handles_missing_api_key(
    tmp_path: Path, seeded_duck_repo, seeded_qdrant_repo
) -> None:
    settings = Settings(DEEPSEEK_API_KEY="", OPENROUTER_API_KEY="", DATA_DIR=tmp_path)
    app = create_app(
        settings=settings,
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
    )
    with TestClient(app) as client:
        blank = client.post("/api/chat/stream", json={"message": "   "})
        assert blank.status_code == 422

        # Without DEEPSEEK_API_KEY, stream must emit structured error event and close cleanly
        resp = client.post("/api/chat/stream", json={"message": "Halo"})
        assert resp.status_code == 200
        events = parse_sse_events(resp.text)
        assert events[-1][0] == "error"
        assert events[-1][1]["code"] == "LLM_NOT_CONFIGURED"


class _StreamingPreambleLLM(BaseChatModel):
    """Simulates DeepSeek emitting a short text preamble before tool_call_chunks."""

    turn: int = 0

    @property
    def _llm_type(self) -> str:
        return "streaming-preamble-mock"

    def bind_tools(self, tools: Sequence[Any], **kwargs: Any) -> _StreamingPreambleLLM:  # type: ignore[override]
        return self

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> ChatResult:
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content="ok"))])

    def _stream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: CallbackManagerForLLMRun | None = None,
        **kwargs: Any,
    ) -> Iterator[ChatGenerationChunk]:
        self.turn += 1
        if self.turn == 1:
            yield ChatGenerationChunk(
                message=AIMessageChunk(content="Saya akan menghitung dulu.")
            )
            yield ChatGenerationChunk(
                message=AIMessageChunk(
                    content="",
                    tool_call_chunks=[
                        {
                            "name": TOOL_QUERY_DATA,
                            "args": json.dumps(
                                {"sql_query": MONTHLY_SQL, "analysis_goal": "Cek"}
                            ),
                            "id": "p1",
                            "index": 0,
                        }
                    ],
                )
            )
        else:
            yield ChatGenerationChunk(
                message=AIMessageChunk(content="Failure rate November adalah 7,54%.")
            )


def test_sse_stream_suppresses_tool_call_preamble_tokens(
    tmp_path: Path, seeded_duck_repo, seeded_qdrant_repo
) -> None:
    """Text emitted before tool_call_chunks in an agent turn must never leak to SSE tokens."""
    settings = Settings(DEEPSEEK_API_KEY="", DATA_DIR=tmp_path)
    runtime = create_agent_runtime(
        settings,
        llm=_StreamingPreambleLLM(),
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
        checkpoint_path=tmp_path / "preamble_ckpt.sqlite",
    )
    try:
        app = create_app(settings=settings, runtime=runtime)
        with TestClient(app) as client:
            resp = client.post(
                "/api/chat/stream",
                json={"message": "Berapa failure rate?", "thread_id": "pre-1"},
            )
            assert resp.status_code == 200
            events = parse_sse_events(resp.text)
            tokens_text = "".join(
                data["delta"] for name, data in events if name == "token"
            )
            assert "Saya akan menghitung dulu." not in tokens_text
            assert "Failure rate November adalah 7,54%." in tokens_text
    finally:
        runtime.close()
