"""The 3 orthogonal agent tools wrapping the pure data repositories.

Each tool uses `response_format="content_and_artifact"`:
- `content` is a compact JSON string fed back to the LLM (token-efficient).
- `artifact` is the full structured payload consumed by the SSE layer (F06) for
  `sql_trace`, `doc_citation`, and `chart` events.
"""

from __future__ import annotations

import json
from typing import Any, Literal, Protocol

from langchain_core.tools import BaseTool, StructuredTool
from pydantic import BaseModel, Field

TOOL_QUERY_DATA = "query_operational_data"
TOOL_SEARCH_DOCS = "search_operational_docs"
TOOL_GENERATE_CHART = "generate_chart"
TOOL_NAMES = (TOOL_QUERY_DATA, TOOL_SEARCH_DOCS, TOOL_GENERATE_CHART)

MAX_CHART_POINTS = 50
MAX_DOC_TOP_K = 8


class SQLRepository(Protocol):
    """Structural contract satisfied by `DuckDBRepository`."""

    def execute_read_only_sql(self, sql_query: str, max_rows: int = 50) -> Any: ...


class DocsRepository(Protocol):
    """Structural contract satisfied by `QdrantHybridRepository`."""

    def search(self, query: str, top_k: int = 5, mode: Any = "hybrid") -> list[Any]: ...


# ---------------------------------------------------------------------------
# Tool argument schemas (exposed to DeepSeek as JSON Schema function definitions)
# ---------------------------------------------------------------------------


class QueryOperationalDataArgs(BaseModel):
    sql_query: str = Field(
        description=(
            "Satu query DuckDB SQL read-only (SELECT atau WITH) terhadap tabel yang tersedia. "
            "Gunakan agregasi (COUNT, SUM, AVG, GROUP BY) agar hasil ringkas (maks 50 baris)."
        )
    )
    analysis_goal: str = Field(
        description="Tujuan analisis singkat dalam Bahasa Indonesia, mis. 'Bandingkan failure rate Okt vs Nov'."
    )


class SearchOperationalDocsArgs(BaseModel):
    query: str = Field(
        description=(
            "Kueri pencarian dokumen operasional (SOP, kamus kode error & SLA, laporan insiden). "
            "Sertakan kata kunci eksak seperti kode error (GW_TIMEOUT_504) atau nama provider."
        )
    )
    top_k: int = Field(default=5, ge=1, le=MAX_DOC_TOP_K, description="Jumlah potongan dokumen.")


class SeriesSpec(BaseModel):
    key: str = Field(description="Nama kolom numerik pada setiap baris `data`.")
    label: str | None = Field(default=None, description="Label legenda yang ramah pengguna.")


class GenerateChartArgs(BaseModel):
    chart_type: Literal["bar", "line", "pie"] = Field(description="Jenis grafik.")
    title: str = Field(description="Judul grafik dalam Bahasa Indonesia.")
    x_key: str = Field(description="Nama kolom kategori/sumbu-X pada setiap baris `data`.")
    series: list[SeriesSpec] = Field(description="Daftar seri numerik yang diplot.")
    data: list[dict[str, Any]] = Field(
        description="Baris data yang DISALIN dari hasil query_operational_data sebelumnya (maks 50)."
    )


# ---------------------------------------------------------------------------
# Pure tool logic (unit-testable without LangChain plumbing)
# ---------------------------------------------------------------------------


def _to_json(payload: dict[str, Any]) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str)


def run_query_operational_data(
    repo: SQLRepository, sql_query: str, analysis_goal: str
) -> tuple[str, dict[str, Any]]:
    """Execute guarded read-only SQL and return (llm_content, sse_artifact)."""
    result = repo.execute_read_only_sql(sql_query)
    artifact: dict[str, Any] = {
        "tool": TOOL_QUERY_DATA,
        "purpose": analysis_goal,
        "sql": result.sql,
        "columns": list(result.columns),
        "rows": list(result.rows),
        "row_count": result.row_count,
        "truncated": result.truncated,
        "execution_ms": result.execution_ms,
        "ok": result.error is None,
        "error": result.error,
        "hint": result.hint,
    }
    if result.error is not None:
        content = {"status": "error", "error": result.error, "hint": result.hint}
    else:
        content = {
            "status": "ok",
            "columns": artifact["columns"],
            "rows": artifact["rows"],
            "row_count": result.row_count,
            "truncated": result.truncated,
        }
    return _to_json(content), artifact


def run_search_operational_docs(
    repo: DocsRepository, query: str, top_k: int = 5
) -> tuple[str, dict[str, Any]]:
    """Run hybrid retrieval and return (llm_content, sse_artifact) with citations."""
    bounded_k = max(1, min(int(top_k), MAX_DOC_TOP_K))
    hits = repo.search(query, top_k=bounded_k, mode="hybrid")
    citations = [
        {
            "source_file": h.source_file,
            "section_title": h.section_title,
            "page_or_part": h.page_or_part,
            "score": round(float(h.score), 4),
            "excerpt": h.excerpt,
        }
        for h in hits
    ]
    artifact = {"tool": TOOL_SEARCH_DOCS, "query": query, "citations": citations, "ok": True}
    if not hits:
        return _to_json(
            {"status": "empty", "message": "Tidak ada dokumen relevan ditemukan."}
        ), artifact
    content = {
        "status": "ok",
        "results": [
            {
                "source_file": h.source_file,
                "section_title": h.section_title,
                "page_or_part": h.page_or_part,
                "text": h.text,
            }
            for h in hits
        ],
    }
    return _to_json(content), artifact


def validate_chart_payload(args: GenerateChartArgs) -> list[str]:
    """Return a list of validation errors (empty list == valid chart)."""
    errors: list[str] = []
    if not args.data:
        errors.append("`data` kosong; jalankan query_operational_data terlebih dahulu.")
    if len(args.data) > MAX_CHART_POINTS:
        errors.append(f"`data` melebihi {MAX_CHART_POINTS} baris.")
    if not args.series:
        errors.append("`series` minimal berisi satu kolom numerik.")
    if args.chart_type == "pie" and len(args.series) != 1:
        errors.append("Grafik pie hanya mendukung tepat satu seri.")

    for idx, row in enumerate(args.data):
        if args.x_key not in row:
            errors.append(f"Baris {idx} tidak memiliki kolom x_key '{args.x_key}'.")
            break
        for spec in args.series:
            value = row.get(spec.key)
            if isinstance(value, bool) or not isinstance(value, int | float):
                errors.append(f"Baris {idx} kolom '{spec.key}' bukan angka (nilai: {value!r}).")
                break
        if errors:
            break
    return errors


def run_generate_chart(args: GenerateChartArgs) -> tuple[str, dict[str, Any]]:
    """Validate a chart spec grounded in prior SQL rows and return (content, artifact)."""
    errors = validate_chart_payload(args)
    if errors:
        artifact = {"tool": TOOL_GENERATE_CHART, "ok": False, "errors": errors}
        return _to_json({"status": "error", "errors": errors}), artifact

    chart = {
        "chart_type": args.chart_type,
        "title": args.title,
        "x_key": args.x_key,
        "series": [
            {"key": s.key, "label": s.label or s.key} for s in args.series
        ],
        "data": args.data,
    }
    artifact = {"tool": TOOL_GENERATE_CHART, "ok": True, "chart": chart}
    content = {
        "status": "ok",
        "message": f"Grafik '{args.title}' ({args.chart_type}, {len(args.data)} titik) siap ditampilkan.",
    }
    return _to_json(content), artifact


# ---------------------------------------------------------------------------
# LangChain tool factory
# ---------------------------------------------------------------------------


def build_agent_tools(sql_repo: SQLRepository, docs_repo: DocsRepository) -> list[BaseTool]:
    """Bind the 3 orthogonal tools to concrete repository instances."""

    def _query(sql_query: str, analysis_goal: str) -> tuple[str, dict[str, Any]]:
        return run_query_operational_data(sql_repo, sql_query, analysis_goal)

    def _search(query: str, top_k: int = 5) -> tuple[str, dict[str, Any]]:
        return run_search_operational_docs(docs_repo, query, top_k)

    def _chart(
        chart_type: Literal["bar", "line", "pie"],
        title: str,
        x_key: str,
        series: list[SeriesSpec] | list[dict[str, Any]],
        data: list[dict[str, Any]],
    ) -> tuple[str, dict[str, Any]]:
        parsed = GenerateChartArgs.model_validate(
            {
                "chart_type": chart_type,
                "title": title,
                "x_key": x_key,
                "series": [s.model_dump() if isinstance(s, SeriesSpec) else s for s in series],
                "data": data,
            }
        )
        return run_generate_chart(parsed)

    return [
        StructuredTool.from_function(
            func=_query,
            name=TOOL_QUERY_DATA,
            description=(
                "Menjalankan query SQL analitik read-only pada data transaksi operasional (DuckDB). "
                "Gunakan untuk SEMUA angka, total, rasio, tren, dan drill-down akar masalah."
            ),
            args_schema=QueryOperationalDataArgs,
            response_format="content_and_artifact",
        ),
        StructuredTool.from_function(
            func=_search,
            name=TOOL_SEARCH_DOCS,
            description=(
                "Mencari dokumen operasional (SOP penanganan transaksi gagal, kamus kode error & SLA "
                "kanal, laporan insiden gateway) via hybrid search. Gunakan untuk prosedur, kebijakan, "
                "definisi kode error, dan penjelasan penyebab insiden — selalu kutip sumbernya."
            ),
            args_schema=SearchOperationalDocsArgs,
            response_format="content_and_artifact",
        ),
        StructuredTool.from_function(
            func=_chart,
            name=TOOL_GENERATE_CHART,
            description=(
                "Membuat spesifikasi grafik (bar/line/pie) dari baris hasil query_operational_data. "
                "Jangan mengarang angka; salin data persis dari hasil query."
            ),
            args_schema=GenerateChartArgs,
            response_format="content_and_artifact",
        ),
    ]
