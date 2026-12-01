# Backend Module Architecture (`backend/`)

## Responsibility

Modular monolith Python (`FastAPI`) service providing SSE chat orchestration, read-only analytical SQL execution, and local hybrid RAG retrieval.

## Internal Package Boundaries

- `backend/app/core/` — `pydantic-settings` configuration (`.env`), structured logging, paths.
- `backend/app/data/` — Pure storage & ingestion repositories:
  - `duckdb_repo.py`: CSV/XLSX ingestion, schema-grounding summary generator, and `read_only=True` analytical SQL executor (`SELECT`/`WITH` only, `LIMIT 50`).
  - `qdrant_repo.py`: Heading-aware PDF/DOCX/TXT chunker and Qdrant Local + FastEmbed (`dense` multilingual + `bm25` sparse RRF) hybrid search.
  - **Constraint:** `backend/app/data/` **MUST NOT** import `fastapi` or `langgraph`.
- `backend/app/agent/` — Thin `LangGraph` cyclic `StateGraph` (`agent <-> tools`) powered by `deepseek-chat`, `SqliteSaver` checkpointer, and the 3 tools (`query_operational_data`, `search_operational_docs`, `generate_chart`).
  - `tools.py`: 3 orthogonal tools using `response_format="content_and_artifact"` (compact JSON `content` for the LLM, full structured `artifact` for SSE `sql_trace` / `doc_citation` / `chart` events in `F06`).
  - `graph.py`: `build_agent_graph()` with bounded SQL self-correction (max 3 failed SQL calls per user turn, then `SQL_RETRY_LIMIT_REACHED`) and a tool-round cap (default 6) that forces tool-free final synthesis instead of `GraphRecursionError`.
  - `prompts.py`: Bahasa Indonesia system prompt grounded in live DuckDB schema + indexed document sections, with mandatory `[Sumber: ...]` citation format.
  - `runtime.py`: composition root (`create_agent_runtime()`) wiring settings, repositories (idempotent first-run ingestion), `ChatOpenAI` → `DEEPSEEK_BASE_URL`, and `SqliteSaver`; all dependencies injectable for offline tests.
- `backend/app/api/` — Thin FastAPI routers (`/api/health`, `/api/chat/stream`, `/api/threads`, `/api/threads/{thread_id}`, `/api/sources`, `/api/sources/upload`).
  - `schemas.py`: typed Pydantic request/response models and SSE frame formatter (`format_sse_event`).
  - `deps.py`: `AppContainer` managing lazy repository/runtime initialization, dependency injection for tests, and prompt refresh on new file uploads.
  - `chat.py`: streams LangGraph `stream_mode=["messages", "updates"]` into typed SSE events (`step`, `sql_trace`, `doc_citation`, `chart`, `token`, `done`, `error`) and reconstructs thread history with attached evidence artifacts.
  - `sources.py`: lists DuckDB tables (with schema & sample rows) and indexed Qdrant documents, and safely validates/ingests uploaded CSV/XLSX/PDF/DOCX/TXT/MD files (extension allowlist, traversal guard, 10 MB cap).
  - **Constraint:** `backend/app/api/` **MUST NOT** execute raw `duckdb.connect` queries or instantiate `fastembed` models directly.
- `backend/scripts/` — Deterministic dataset & document seed CLI (`seed_data.py`).
- `backend/tests/` — Unit, integration, and `e2e/` pytest suites.
