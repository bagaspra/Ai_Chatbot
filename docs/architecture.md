# System Architecture Specification

## 1. System Purpose & Problem Fit

The **AI-Powered Data Analytics Chatbot** enables business and operational teams to analyze structured transaction records and search unstructured operational documents (SOPs, error dictionaries, incident reports) using natural Bahasa Indonesia conversation.

It addresses all five operational question archetypes from the specification:
- **Category A (Data Exploration):** Aggregations, volume rankings, and status distributions via DuckDB SQL.
- **Category B (Trend & Comparison):** Month-over-month deltas, 3-month rolling success rates, and category shifts via OLAP SQL + inline charts.
- **Category C (Problem Investigation):** Multi-step anomaly drill-down across channels, categories, dates, and error codes.
- **Category D (Document-based Questions):** SOP lookup and failure-handling comparison with exact document/section citations.
- **Category E (Follow-up & Cross-Source Synthesis):** Stateful multi-turn drill-down combining SQL evidence with SOP/incident root-cause explanations.

---

## 2. Layered Architecture & Dependency Direction

```mermaid
flowchart TB
    subgraph UI["frontend/ (Next.js App Router + Tailwind + shadcn/ui)"]
        Chat["Chat Stream & Starter Prompts"]
        Trace["Collapsible SQL & Citation Evidence Drawer"]
        Chart["Recharts Visualizer (Bar / Line / Pie)"]
        Explorer["Data & Document Source Explorer"]
    end

    subgraph API["backend/app/api/ (FastAPI Thin HTTP + SSE Layer)"]
        ChatRoute["POST /api/chat/stream (SSE)"]
        ThreadRoute["GET /api/threads/{thread_id}"]
        SourceRoute["GET & POST /api/sources"]
        HealthRoute["GET /api/health"]
    end

    subgraph Agent["backend/app/agent/ (Thin LangGraph ReAct Core)"]
        Graph["Cyclic StateGraph (agent <-> tools)"]
        Prompt["Schema-Grounded System Prompt"]
        Tools["3 Orthogonal Tools + Guardrails"]
        Memory["SqliteSaver Thread Checkpointer"]
    end

    subgraph Data["backend/app/data/ (Storage & Ingestion Repositories)"]
        DuckRepo["DuckDBRepository (read_only=True for Agent)"]
        QdrantRepo["QdrantHybridRepository (FastEmbed Dense + BM25)"]
        Seeder["Deterministic Payment Ops Seed & Parser"]
    end

    UI --> API
    API --> Agent
    API --> Data
    Agent --> Data
```

### Strict Dependency Invariants (Enforced by `.harness/arch-rules.json`)
1. `frontend/` communicates **only** with `backend/app/api/` via HTTP/SSE (`NEXT_PUBLIC_API_BASE_URL`). It never imports database clients or holds `DEEPSEEK_API_KEY`.
2. `backend/app/api/` handles HTTP validation, file upload sanitization, and SSE serialization. It **never** executes raw SQL strings or FastEmbed models directly.
3. `backend/app/agent/` orchestrates `StateGraph`, `deepseek-chat`, and tool wrappers calling `backend/app/data/` repositories.
4. `backend/app/data/` encapsulates DuckDB and Qdrant Local operations and **never** imports `fastapi` or `langgraph`.

---

## 3. Data & Knowledge Schema Design

### 3.1 Structured Operational Table (`DuckDB`: `transactions`)
Seeded deterministically across 4 months of Payment Gateway operations (~12,000–20,000 rows) with planted, realistic anomalies for root-cause investigation:
- `transaction_id` (`VARCHAR`, PK)
- `created_at` (`TIMESTAMP`) & `tx_date` (`DATE`)
- `channel` (`VARCHAR`: `QRIS`, `Virtual Account`, `E-Wallet`, `Credit Card`)
- `category` (`VARCHAR`: `Retail & E-Commerce`, `Bill Payment`, `Top-Up & Digital`, `Travel & Ticketing`)
- `provider` (`VARCHAR`: partner bank/acquirer code)
- `amount_idr` (`BIGINT`: integer Rupiah amount)
- `status` (`VARCHAR`: `SUCCESS`, `FAILED`, `PENDING`, `REFUNDED`)
- `error_code` (`VARCHAR`, nullable: e.g., `GW_TIMEOUT_504`, `INSUFFICIENT_BALANCE`, `INVALID_PIN`, `ISSUER_DOWN_502`, `RATE_LIMIT_429`)
- `latency_ms` (`INTEGER`)

### 3.2 Unstructured Operational Documents (`Qdrant Local`: `operational_docs`)
Parsed from `.pdf`, `.docx`, and `.txt` with heading-aware chunking:
1. `SOP_Penanganan_Transaksi_Gagal.pdf` — Step-by-step handling, reconciliation, auto-reversal vs manual refund rules, and escalation SLAs by failure type.
2. `Kamus_Kode_Error_dan_SLA_Kanal.docx` — Technical definitions of error codes (`GW_TIMEOUT_504`, `ISSUER_DOWN_502`, etc.), affected channels, and mitigation steps.
3. `Laporan_Insiden_Operasional_Gateway.txt` — Dated operational incident & gateway maintenance post-mortem explaining the exact failure spike observed in the structured transaction data.

Each Qdrant point stores:
- **Named Vectors:** `dense` (FastEmbed multilingual dense vector) + `bm25` (FastEmbed sparse BM25 vector), queried with **Reciprocal Rank Fusion (RRF)**.
- **Payload Metadata:** `doc_id`, `source_file`, `file_type`, `section_title`, `page_or_part`, `text`.

---

## 4. Agent Tool Contracts

1. **`query_operational_data(sql_query: str, analysis_goal: str)`**
   - Validates `sql_query` starts with `SELECT` or `WITH` and contains zero forbidden DDL/DML tokens.
   - Executes against `DuckDB` in `read_only=True` mode, wrapping/capping output to `50` rows maximum.
   - Returns `{ columns, rows, row_count, truncated, execution_ms }` or `{ error, hint }` for self-correction (up to 3 retries).
2. **`search_operational_docs(query: str, top_k: int = 5)`**
   - Executes Qdrant Hybrid Search (`dense` + `bm25` RRF).
   - Returns ranked chunks with `{ source_file, section_title, page_or_part, score, excerpt }`.
3. **`generate_chart(chart_type: Literal["bar", "line", "pie"], title: str, x_key: str, series: list[SeriesSpec], data: list[dict])`**
   - Validates non-empty numeric series grounded in prior SQL results and emits a structured chart payload rendered inline by `Recharts`.

---

## 5. Server-Sent Events (SSE) Contract (`POST /api/chat/stream`)

Request body:
```json
{
  "message": "Mengapa tingkat kegagalan transaksi meningkat dibandingkan bulan sebelumnya?",
  "thread_id": "thread-uuid-001"
}
```

Streamed SSE events (`event: <type>\ndata: <json>\n\n`):
- `step`: `{ "status": "running", "label": "Menjalankan query analitik transaksi..." }`
- `sql_trace`: `{ "purpose": "...", "sql": "SELECT ...", "columns": [...], "rows": [...], "execution_ms": 12 }`
- `doc_citation`: `{ "query": "...", "citations": [{ "source_file": "SOP_Penanganan_Transaksi_Gagal.pdf", "section_title": "3.2 Kegagalan Timeout Gateway", "page_or_part": "Hal. 4", "excerpt": "..." }] }`
- `chart`: `{ "chart_type": "bar", "title": "...", "x_key": "channel", "series": [...], "data": [...] }`
- `token`: `{ "delta": "Berdasarkan data transaksi..." }`
- `done`: `{ "thread_id": "thread-uuid-001", "turn_ms": 2840 }`
- `error`: `{ "code": "AGENT_ERROR", "message": "..." }`

---

## 6. Evaluation Architecture (3-Layer Hybrid Evaluation — Feature `F08`)

Evaluated against a curated **15-question Golden Benchmark** (`backend/tests/eval/golden_dataset.json`, 3 questions per Category A–E) via `backend/scripts/evaluate_system.py`:

| Eval Layer | Target Component | Metrics | Execution Mode |
|---|---|---|---|
| **1. Deterministic Data & Tool Match** | Agent Routing & DuckDB SQL (Cat. A, B, C, E) | `Tool Recall (%)`, `SQL Valid Rate (%)`, `Ground-Truth Fact Match (%)` | `--mode deterministic` / `full` |
| **2. Information Retrieval Quality** | Qdrant Hybrid Search (Cat. D, E) | `Hit Rate@5`, `MRR` (Dense-only vs Hybrid Dense+BM25 comparison) | `--mode deterministic` / `full` |
| **3. RAGAS-Inspired LLM Judge** | Final Narrative Synthesis (Cat. A–E) | `Faithfulness` (0–1), `Answer Completeness` (0–1) via structured `deepseek-chat` judge | `--mode full` (skips gracefully to deterministic mode if `DEEPSEEK_API_KEY` is unset in offline CI) |

