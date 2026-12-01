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
- `backend/app/api/` — Thin FastAPI routers (`/api/health`, `/api/chat/stream`, `/api/threads`, `/api/sources`).
  - **Constraint:** `backend/app/api/` **MUST NOT** execute raw `duckdb.connect` queries or instantiate `fastembed` models directly.
- `backend/scripts/` — Deterministic dataset & document seed CLI (`seed_data.py`).
- `backend/tests/` — Unit, integration, and `e2e/` pytest suites.
