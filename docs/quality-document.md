# Quality Document

Quality scorecard across product domains and architectural layers for the **AI-Powered Data Analytics Chatbot**. Update module grades (`A/B/C/D`) during every session Clock-Out when touching a module.

**Grading Scale:**
- **A**: All 3 verification layers passing, clean architectural boundaries, deterministic tests, zero tech debt.
- **B**: Verification passing, clean boundaries, minor edge-case test or UX polish remaining.
- **C**: Partially implemented or missing automated test coverage across one or more layers.
- **D**: Not yet implemented, failing verification, or violating architectural boundaries.

---

## Product Domains

| Domain | Feature IDs | Grade | Verification | Agent Legibility | Test Stability | Key Gaps / Status | Last Updated |
|---|---|---|---|---|---|---|---|
| Harness & Repo Governance | Setup | **A** | Passing (`init.sh`, validators) | High | Stable | Complete | 2026-12-01 |
| Data & Document Seeding | `F02` | **A** | Passing (`test_seed_data.py` 3/3, `--verify` clean) | High | Stable | 15,200 rows + 3 multi-format docs complete | 2026-12-01 |
| Structured SQL Analytics (`DuckDB`) | `F03` | **A** | Passing (`test_duckdb_repo.py` 15/15, `test_duckdb_analytics.py` 3/3) | High | Stable | Read-only guardrails, schema grounding & OLAP complete | 2026-12-01 |
| Hybrid Document RAG (`Qdrant + FastEmbed`) | `F04` | **A** | Passing (`test_qdrant_repo.py` 4/4, `test_rag_recall.py` 5/5) | High | Stable | Local Dense+BM25 RRF hybrid search & heading-aware chunking complete | 2026-12-01 |
| ReAct Investigation Agent (`LangGraph`) | `F05` | **A** | Passing (`test_agent_graph.py` 10/10, `test_agent_integration.py` 2/2 incl. live DeepSeek) | High | Stable | Single ReAct graph, 3 tools, bounded retries & SqliteSaver memory complete | 2026-12-03 |
| Streaming Chat & Sources API (`FastAPI`) | `F01`, `F06` | **A** | Passing (`test_health.py` 3/3, `test_api_sse.py` 2/2, `test_api_sources.py` 3/3, `e2e/test_chat_flow.py` 1/1) | High | Stable | Health, SSE chat stream, thread history & safe source upload complete | 2026-12-01 |
| Interactive Analytics UI (`Next.js`) | `F01`, `F07`, `F08`, `F10` | **A** | Passing (`tsc`, `eslint`, `10/10` tests, `next build`) | High | Stable | Streaming chat, Evidence Trace, Recharts, Data Explorer, plain-language homepage copy | 2026-12-03 |
| Conversational Grounding & Answer Calibration | `F09` | **A** | Passing (prompt tests `10/10`, frontend `10/10`, live casual probes) | High | Stable | Relative dates, arithmetic/Markdown consistency, natural polite starters, adaptive verbosity | 2026-12-03 |
| 3-Layer Hybrid Evaluation & Docs | `F08` | **A** | Passing (`test_eval_suite.py` 3/3, `evaluate_system.py --mode full`) | High | Stable | 15-question Golden Dataset (`100%` Fact Match, `0.997` Faithfulness) & `README.md` complete | 2026-12-03 |

---

## Architectural Layers

| Layer | Path | Grade | Boundary Enforcement | Key Invariant | Last Updated |
|---|---|---|---|---|---|
| Frontend UI | `frontend/` | **A** | Automated (`make check-arch` PASS) | Never imports DB/LLM SDKs or secrets; SSE chat + Recharts + Evidence Trace verified | 2026-12-02 |
| HTTP & SSE API | `backend/app/api/` | **A** | Automated (`make check-arch` PASS) | Thin transport only; no raw SQL or FastEmbed calls | 2026-12-01 |
| Agent & Tools | `backend/app/agent/` | **A** | Automated (`make check-arch` PASS) | Single ReAct `StateGraph`, 3 tools, bounded retries | 2026-12-01 |
| Data Repositories | `backend/app/data/` | **A** | Automated (`make check-arch` PASS) | DuckDB read-only SQL & Qdrant Local FastEmbed Hybrid RAG complete | 2026-12-01 |

---

## Change History

### 2026-12-03 (F10 follow-up - README and Architecture Diagram)
- **Changes:** Rewrote `README.md` around the essentials (what the app does, architecture, installation, testing, example questions), removed the engineering trade-off essay and category labels, documented DeepSeek and OpenRouter setup including `OPENROUTER_MODELS`, and replaced the Mermaid diagram with an end-to-end vector flow diagram (`docs/architecture.svg`) that renders cleanly on GitHub. `docs/architecture.md` now reuses the same image.
- **Verification:** Markdown link and SVG XML checks passed; no em dash characters remain in `README.md`; frontend and backend suites unchanged.
- **Next review trigger:** Pre-demo rehearsal.

### 2026-12-03 (Session F10 - Homepage Copy & Navbar Cleanup)
- **Changes:** Implemented `F10` (`Homepage Copy Simplification & Navbar Cleanup`): rewrote the hero description in `frontend/src/components/chat/starter-prompts.tsx` using plain business Bahasa Indonesia, and removed the `DuckDB Read-Only`, `Hybrid Dense + BM25`, and model-status pills from `frontend/src/components/chat/chat-workspace.tsx` along with their now-unused imports.
- **Verification:** `bash scripts/verify-feature.sh F10` passed all three layers (`tsc` + `eslint`, frontend `10/10` tests, `next build`) plus the architecture gate.
- **Domains promoted:** `Interactive Analytics UI (Next.js)` copy updated for non-technical users; no grade change (remains `A`).
- **Next review trigger:** Pre-demo rehearsal.

### 2026-12-03 (Session F09 — Conversational Polish)
- **Changes:** Implemented `F09` (`Conversational Grounding, Tone & Answer Calibration`): explicit time context plus relative-date mapping in `backend/app/agent/prompts.py`, arithmetic/Markdown consistency rules, frontend `normalizeMarkdown` guard for collapsed bold spans (`frontend/src/lib/citation-parser.mjs`), natural-polite Category A–E starter prompts (`frontend/src/lib/workspace-meta.mjs`), and adaptive answer verbosity (short for simple counts, full evidence for investigations). Live probes: simple count `400` chars with no unsolicited recommendations; investigation `3.569` chars with citations; relative-date question correctly states data ends `30 November 2026`.
- **Verification:** Backend `55/55` tests, frontend `10/10` tests, `ruff` clean, `evaluate_system.py --mode full` (`100%` Fact Match, `0.997` Faithfulness, `1.000` Completeness).
- **Domains promoted:** `Conversational Grounding & Answer Calibration` added as Grade `A`.
- **Next review trigger:** Pre-demo rehearsal.

### 2026-12-02 (Session F08 — Final Release)
- **Changes:** Implemented `F08` (`Data Explorer Drawer, 3-Layer Hybrid Evaluation Suite & Demo Polish`): `DataExplorerDialog` (`frontend/src/components/sources/data-explorer-dialog.tsx`), 15-question Golden Dataset (`golden_dataset.json`), `evaluate_system.py` (`--mode deterministic` & `--mode full`), `test_eval_suite.py` (`3/3`), `docs/eval_results.json` (`100%` Fact Match, `0.9167` Hybrid MRR, `1.000` Faithfulness & Completeness), and comprehensive `README.md`. Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `Interactive Analytics UI (Next.js)` (`B` -> `A`), `3-Layer Hybrid Evaluation & Docs` -> `A` (**All domains & layers now Grade A**).
- **Next review trigger:** Pre-demo rehearsal or post-interview enhancements.

### 2026-12-02 (Session F07)
- **Changes:** Implemented `F07` (`Next.js Chat Workspace, Evidence Trace & Interactive Charts`): incremental SSE client (`sse-parser.mjs`, `api-client.ts`), `ChatWorkspace`, `StarterPrompts` (Categories A–E), IME-safe auto-growing `ChatComposer`, `EvidenceTrace`, `AnalyticsChart` (Recharts), `ThreadSidebar` / `MobileHistoryDrawer`, and `sse-parser.test.mjs` (`7/7` total frontend tests). Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `Frontend UI` layer (`B` -> `A`); `Interactive Analytics UI` updated with `F07` passing (`F08` Data Explorer remaining).
- **Next review trigger:** Completion of Feature `F08`.

### 2026-12-01 (Session F06)
- **Changes:** Implemented `F06` (`FastAPI SSE Streaming & Knowledge Source API`): `backend/app/api/{schemas,deps,chat,sources}.py`, lifespan wiring in `main.py`, `test_api_sse.py` (2 tests), `test_api_sources.py` (3 tests), and `e2e/test_chat_flow.py` (1 E2E test). Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `Streaming Chat & Sources API (FastAPI)` (`B` -> `A`), `HTTP & SSE API` layer (`B` -> `A`).
- **Next review trigger:** Completion of Feature `F07`.

### 2026-12-01 (Session F05)
- **Changes:** Implemented `F05` (`Thin LangGraph ReAct Agent, 3 Orthogonal Tools & Session Memory`): `backend/app/agent/{tools,graph,prompts,runtime}.py`, deterministic `ScriptedChatModel` fixture, `test_agent_graph.py` (9 tests), `test_agent_integration.py` (recorded C+E investigation + live DeepSeek). Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `ReAct Investigation Agent (LangGraph)` (`D` -> `A`), `Agent & Tools` layer (`D` -> `A`).
- **Next review trigger:** Completion of Feature `F06`.

### 2026-12-01 (Session F04)
- **Changes:** Implemented `F04` (`Qdrant Local + FastEmbed Hybrid RAG Repository`): `backend/app/data/qdrant_repo.py`, `test_qdrant_repo.py` (4 tests), and `test_rag_recall.py` (5 Category D & E Top-3 recall tests). Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `Hybrid Document RAG (Qdrant + FastEmbed)` (`D` -> `A`), `Data Repositories` layer (`B` -> `A`).
- **Next review trigger:** Completion of Feature `F05`.

### 2026-12-01 (Session F03)
- **Changes:** Implemented `F03` (`DuckDB Read-Only Analytical Repository & SQL Guardrails`): `backend/app/data/duckdb_repo.py`, `test_duckdb_repo.py` (15 tests), and `test_duckdb_analytics.py` (3 Category A–C OLAP tests). Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `Structured SQL Analytics (DuckDB)` (`D` -> `A`), `Data Repositories` layer (`D` -> `B`).
- **Next review trigger:** Completion of Feature `F04`.

### 2026-12-01 (Session F02)
- **Changes:** Implemented `F02` (`Operational Dataset & Multi-Format SOP Document Seeding`): deterministic 15,200-row Payment Gateway transaction dataset (`CSV` + `XLSX`) with calibrated Nov 12–26 `BANK_BCA_VA` (`GW_TIMEOUT_504`) anomaly plus Bahasa Indonesia `PDF`, `DOCX`, and `TXT` operational documents. Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `Data & Document Seeding` (`D` -> `A`).
- **Next review trigger:** Completion of Feature `F03`.

### 2026-12-01 (Session F01)
- **Changes:** Implemented `F01` (`Monorepo Scaffold, Configuration & Health Endpoint`): FastAPI config & `/api/health` + Next.js 15.5 Tailwind/shadcn workspace shell. Evaluator Rubric grades: Correctness `A`, Arch Compliance `A`, Test Coverage `A`, Verification Evidence `A`, Clean State `A`.
- **Domains promoted:** `Streaming Chat & Sources API` (`D` -> `B`), `Interactive Analytics UI` (`D` -> `B`), `Frontend UI` layer (`D` -> `B`), `HTTP & SSE API` layer (`D` -> `B`).
- **Next review trigger:** Completion of Feature `F02`.

### 2026-12-01 (Initial Harness)
- **Changes:** Initialized full Harness Engineering suite (`AGENTS.md`, `DECISIONS.md`, `docs/architecture.md`, `feature_list.json`, `PROGRESS.md`, `session-handoff.md`, `Makefile`, `.harness/`, `scripts/`, `templates/`).
- **Domains promoted:** `Harness & Repo Governance` -> **A**.
- **Next review trigger:** Completion of Feature `F01`.
