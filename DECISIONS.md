# Architectural Decision Records (DECISIONS.md)

This file logs core architectural decisions and their rationale so future sessions and reviewers understand **why** each choice was made and do not introduce conflicting patterns.

---

## ADR-001: Single Cyclic ReAct Agent (`LangGraph StateGraph`) Instead of Binary Router or Multi-Agent Swarm

- **Date:** 2026-12-01
- **Status:** Accepted
- **Context:** The chatbot must answer 5 categories of operational questions: (A) Data Exploration, (B) Trend & Comparison, (C) Problem Investigation, (D) Document-based SOP/Incident queries, and (E) Multi-turn Follow-up & Cross-Source Synthesis.
- **Decision:** Use a single **Thin LangGraph `StateGraph`** (`agent <-> tools`) equipped with 3 orthogonal tools (`query_operational_data`, `search_operational_docs`, `generate_chart`) and `SqliteSaver` thread checkpointing.
- **Why (Rationale):**
  - A rigid **Binary Intent Router (`SQL vs RAG`)** fails on Category C & E questions where the agent must first isolate an anomaly in SQL (e.g., spike in failed transactions on a specific channel/error code) and then look up the corresponding SOP or incident report in documents within the same turn.
  - A **Multi-Agent Swarm** adds 3–4x LLM round-trip latency, token duplication, and handoff fragility without improving accuracy over a single well-grounded tool-calling loop.
  - Thin `LangGraph` provides explicit state transitions, bounded SQL self-correction retries, `thread_id` follow-up memory, and clean intermediate event streaming (`astream_events`) for the UI.

---

## ADR-002: DeepSeek Chat API + Local `FastEmbed` Hybrid Search (`Qdrant Local`)

- **Date:** 2026-12-01
- **Status:** Accepted
- **Context:** We use DeepSeek (`https://api.deepseek.com`, model `deepseek-chat`) for LLM reasoning and tool calling. However, the official DeepSeek API does **not** expose an `/embeddings` endpoint. Furthermore, operational documents contain both Bahasa Indonesia prose and exact technical identifiers (error codes like `GW_TIMEOUT_504`, SLA numbers, channel names).
- **Decision:** Decouple chat generation from embeddings by running **FastEmbed (ONNX CPU runtime)** locally inside **Qdrant Local** persistence mode, combining **Multilingual Dense Embeddings** (`paraphrase-multilingual-MiniLM-L12-v2` / `multilingual-e5-small`) with **BM25 Sparse Embeddings** via Reciprocal Rank Fusion (RRF).
- **Why (Rationale):**
  - Zero external embedding API dependency or cost; avoids multi-GB PyTorch/CUDA installations via ONNX Runtime.
  - Sub-30ms local retrieval latency.
  - **Hybrid Search (Dense + BM25)** prevents pure-vector misses on exact error codes while preserving cross-phrasing semantic understanding in Bahasa Indonesia.

---

## ADR-003: Embedded `DuckDB` (Read-Only OLAP) Over SQLite or External PostgreSQL

- **Date:** 2026-12-01
- **Status:** Accepted
- **Context:** Structured data sources include SQL tables, CSV, and Excel operational transaction logs requiring analytical aggregations, month-over-month comparisons, failure-rate breakdowns, and window functions.
- **Decision:** Use embedded **DuckDB** (`data/analytics.duckdb`) for structured data storage and query execution, with agent queries strictly executed over a `read_only=True` connection, `SELECT`/`WITH` validation, and automatic `LIMIT 50` row capping.
- **Why (Rationale):**
  - DuckDB is purpose-built for **OLAP** (`DATE_TRUNC`, `FILTER (WHERE ...)`, `LAG()`, percentile/ratio aggregations) and natively ingests CSV/Parquet/Excel frames orders of magnitude cleaner than SQLite.
  - Zero-infra file-based persistence ensures reviewers cloning the GitHub repository can run the system in one command without Docker daemon issues.
  - Read-only mode + statement validation + row limits eliminate destructive SQL risk and LLM context overflow.

---

## ADR-004: Modular Monolith `FastAPI` + `Next.js` (`shadcn/ui` + `Recharts`) over SSE

- **Date:** 2026-12-01
- **Status:** Accepted
- **Context:** Live technical presentation requires a responsive, transparent UI without a separate slide deck—showing not just text answers, but interactive charts and verifiable SQL/document evidence.
- **Decision:** Serve backend endpoints from a modular monolith **FastAPI** application streaming typed **Server-Sent Events (SSE)** (`POST /api/chat/stream`) to a **Next.js (React, Tailwind CSS, shadcn/ui, Recharts)** frontend.
- **Why (Rationale):**
  - SSE over standard HTTP matches unidirectional per-turn streaming (tool steps, SQL trace, citations, chart JSON spec, markdown tokens) without WebSocket state complexity.
  - Separating `frontend/` and `backend/app/{api,agent,data}` enforces clean architectural boundaries (`make check-arch`) while keeping deployment simple.

---

## ADR-005: 3-Layer Hybrid Evaluation Suite Instead of Standalone `RAGAS`

- **Date:** 2026-12-01
- **Status:** Accepted
- **Context:** Evaluating a hybrid Text-to-SQL + Document RAG + Multi-Step Investigation chatbot requires verifying both numerical accuracy and narrative groundedness across Question Categories A–E.
- **Decision:** Implement a lightweight **3-Layer Hybrid Evaluation Suite** (`backend/scripts/evaluate_system.py` over a 15-question Golden Dataset in `backend/tests/eval/golden_dataset.json`) instead of relying solely on the `ragas` library:
  1. **Layer 1 — Deterministic Tool & SQL Fact Accuracy (No LLM):** Checks expected tool routing (`query_operational_data` vs `search_operational_docs` vs both), zero SQL syntax errors, and exact ground-truth metric/entity match against seeded data.
  2. **Layer 2 — Deterministic IR Retrieval Quality (No LLM):** Measures `Hit Rate@5` and `MRR` (*Mean Reciprocal Rank*) on Qdrant chunks (including Dense-only vs Hybrid Dense+BM25 ablation).
  3. **Layer 3 — RAGAS-Inspired LLM-as-a-Judge (`deepseek-chat` Structured JSON):** Evaluates final synthesized responses on **Faithfulness** (0.0–1.0: zero unsupported numbers/claims outside SQL + cited chunks) and **Answer Completeness** (0.0–1.0).
- **Why (Rationale):**
  - Pure `RAGAS` has a critical blind spot on analytical SQL: if an agent writes a logically wrong SQL query and faithfully repeats the wrong number, `RAGAS` scores Faithfulness = `1.0` even though the business answer is wrong.
  - Avoids heavy `ragas` dependency bloat and multi-prompt JSON parsing flakiness on non-OpenAI endpoints while preserving rigorous quantitative metrics for the technical interview.

