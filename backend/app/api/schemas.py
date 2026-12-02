"""Typed HTTP & Server-Sent Events (SSE) schemas for the FastAPI transport layer."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatStreamRequest(BaseModel):
    """Request payload for POST /api/chat/stream."""

    message: str = Field(..., min_length=1, max_length=4000)
    thread_id: str | None = Field(default=None, max_length=128)
    provider: Literal["deepseek", "openrouter"] | None = Field(default=None)


class SQLTracePayload(BaseModel):
    """Structured SQL execution evidence streamed to the UI."""

    purpose: str
    sql: str
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    truncated: bool = False
    execution_ms: float
    ok: bool = True
    error: str | None = None


class CitationItem(BaseModel):
    """Single retrieved operational document passage."""

    source_file: str
    section_title: str
    page_or_part: str
    score: float
    excerpt: str


class DocCitationPayload(BaseModel):
    """Document retrieval evidence streamed to the UI."""

    query: str
    citations: list[CitationItem]


class ChartSeriesItem(BaseModel):
    """Single numeric chart series definition."""

    key: str
    label: str


class ChartPayload(BaseModel):
    """Structured chart specification rendered inline by Recharts."""

    chart_type: Literal["bar", "line", "pie"]
    title: str
    x_key: str
    series: list[ChartSeriesItem]
    data: list[dict[str, Any]]


class ThreadMessageItem(BaseModel):
    """Reconstructed conversation message with attached evidence artifacts."""

    role: Literal["user", "assistant"]
    content: str
    sql_traces: list[SQLTracePayload] = Field(default_factory=list)
    doc_citations: list[DocCitationPayload] = Field(default_factory=list)
    charts: list[ChartPayload] = Field(default_factory=list)


class ThreadHistoryResponse(BaseModel):
    """Response payload for GET /api/threads/{thread_id}."""

    thread_id: str
    messages: list[ThreadMessageItem]


class ThreadSummaryItem(BaseModel):
    """Compact thread preview for the chat history sidebar."""

    thread_id: str
    title: str
    message_count: int


class ThreadListResponse(BaseModel):
    """Response payload for GET /api/threads."""

    threads: list[ThreadSummaryItem]


class TableColumnItem(BaseModel):
    """Column name and DuckDB data type."""

    name: str
    data_type: str


class TableSourceItem(BaseModel):
    """Structured DuckDB table metadata and preview rows."""

    table_name: str
    row_count: int
    columns: list[TableColumnItem]
    date_bounds: dict[str, dict[str, str]] = Field(default_factory=dict)
    enum_values: dict[str, list[str]] = Field(default_factory=dict)
    sample_rows: list[dict[str, Any]] = Field(default_factory=list)


class DocumentSourceItem(BaseModel):
    """Indexed operational document summary from Qdrant Local."""

    source_file: str
    file_type: str
    chunk_count: int
    sections: list[str] = Field(default_factory=list)


class SourcesListResponse(BaseModel):
    """Response payload for GET /api/sources."""

    tables: list[TableSourceItem]
    documents: list[DocumentSourceItem]


class UploadSourceResponse(BaseModel):
    """Response payload for POST /api/sources/upload."""

    status: Literal["ingested"] = "ingested"
    source_type: Literal["structured", "document"]
    filename: str
    ingested_tables: dict[str, int] = Field(default_factory=dict)
    chunk_count: int = 0


def format_sse_event(event: str, data: dict[str, Any]) -> str:
    """Serialize a typed Server-Sent Event frame (`event: ...\\ndata: ...\\n\\n`)."""
    payload = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event}\ndata: {payload}\n\n"
