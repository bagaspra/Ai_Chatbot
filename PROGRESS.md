# Session Progress Log

## Current State

- **Last Updated:** 2026-12-03
- **Last Commit:** `b61bb60` + final state commit | `main` clean, 17 commits ahead of `origin/main`, push pending
- **Current Objective:** Completed Feature `F10` (`Homepage Copy Simplification & Navbar Cleanup`) — **All 10/10 Features Complete (`VCR = 10/10 = 1.00`)**
- **Active Feature:** None (`10` passing: `F01`–`F10`, `0` active — `VCR = 10/10 = 1.00`)
- **Test Status:** Backend `pytest` (`55/55` passing incl. live DeepSeek, `ruff` 0 errors) | 3-Layer Eval (`100%` SQL Valid, `100%` Fact Match, `0.9167` Hybrid MRR, `0.997` Faithfulness, `1.000` Completeness) | Frontend `tsc`, `eslint`, `node --test` (`10/10` passing), and `next build` passing

## What's Done

- [x] Established full L03–L12 Harness Engineering suite (`100/100` on `validate-harness.mjs`, `73/73` on `audit-harness.sh`).
- [x] **Feature `F01` (`passing`)**: Monorepo scaffold (`FastAPI` `/api/health` + `Next.js 15.5` Tailwind/shadcn shell + `.venv` Python 3.11).
- [x] **Feature `F02` (`passing`)**: Deterministic Payment Gateway dataset (`15,200` rows CSV + XLSX) and 3 Bahasa Indonesia docs (`PDF`, `DOCX`, `TXT`).
- [x] **Feature `F03` (`passing`)**: `DuckDBRepository` read-only SQL guardrails (`SELECT`/`WITH`-only, `LIMIT 50`, schema grounding).
- [x] **Feature `F04` (`passing`)**: `QdrantHybridRepository` heading-aware chunking + local FastEmbed dense/BM25 RRF hybrid search.
- [x] **Feature `F05` (`passing`)**: Thin LangGraph single ReAct `StateGraph` (`agent <-> tools`), 3 orthogonal tools, bounded SQL self-correction, and `SqliteSaver` memory.
- [x] **Feature `F06` (`passing`)**: FastAPI SSE streaming (`POST /api/chat/stream`), thread history (`GET /api/threads`, `GET /api/threads/{thread_id}`), and safe source inspection/upload (`GET /POST /api/sources`).
- [x] **Feature `F07` (`passing`)**: Next.js streaming analytics workspace, Category A–E starter prompts, IME-safe auto-growing composer, collapsible SQL & Citation Evidence drawer, Recharts renderer, and thread history sidebar.
- [x] **Feature `F08` (`passing`)**:
  - Built `DataExplorerDialog` (`frontend/src/components/sources/data-explorer-dialog.tsx`) wired to `GET /api/sources` and `POST /api/sources/upload` (DuckDB schema, date bounds, 5 sample rows, Qdrant indexed document chunks/sections, and live CSV/XLSX/PDF/DOCX/TXT/MD upload).
  - Created the 15-question Bahasa Indonesia Golden Dataset (`backend/tests/eval/golden_dataset.json`, 3 per Category A–E) and `backend/scripts/evaluate_system.py` (`--mode deterministic` & `--mode full`) plus unit tests (`backend/tests/test_eval_suite.py`).
  - Enhanced H1 document-title inheritance in `parse_text_chunks` (`qdrant_repo.py`) and full-evidence context in the LLM Judge, achieving **100% Live Fact Match (`15/15`)**, **0.9167 Hybrid MRR (+0.0278 over Dense)**, **1.000 Faithfulness**, and **1.000 Completeness** (`docs/eval_results.json`).
  - Authored comprehensive interview-ready `README.md` with architecture diagram, ADR rationale, quantitative evaluation scorecard, Quick Start, and live demo script.
- [x] **Feature `F09` (`passing`)**: Conversational grounding, tone, and answer calibration.
  - Added explicit time context and relative-date mapping in `backend/app/agent/prompts.py`; live probe now says data ends 30 November 2026 instead of mislabeling November as "bulan ini".
  - Added arithmetic-consistency and Markdown rules; added frontend `normalizeMarkdown` guard for collapsed `****` spans.
  - Rewrote Category A–E starter prompts in natural, polite Indonesian (no slang) with unit-test enforcement.
  - Added adaptive verbosity: simple count answers dropped to ~400 chars with no unsolicited recommendations; investigations remain ~3.569 chars with citations.
  - Fixed `scripts/verify-feature.sh` stdin consumption so multi-layer gates actually run every layer.
- [x] **Feature `F10` (`passing`)**: Homepage copy simplification and navbar cleanup.
  - Rewrote the hero description in plain Bahasa Indonesia (no DuckDB, hybrid retrieval, or model names).
  - Removed the three technical status pills (`DuckDB Read-Only`, `Hybrid Dense + BM25`, model-active badge) from the navbar, keeping only product identity and the `Data & Dokumen` action.
  - Simplified `README.md` to application overview, architecture, installation, testing, and example questions; removed trade-off/ADR detail and category labels, documented OpenRouter setup, and replaced the Mermaid diagram with an end-to-end vector flow diagram (`docs/architecture.svg`).

## In Progress

- [ ] None (`WIP=0`; all features `F01`–`F10` verified `passing`).

## Next Steps

1. Run Backend (`uvicorn backend.app.main:app --reload --port 8000`) and Frontend (`cd frontend && npm run dev`) for live interview demo.
2. Push commits to `origin/main` when ready for final submission (`git push origin main`), and rotate `DEEPSEEK_API_KEY` after the interview demo.

## Blockers

- None.

## Files Modified

- `frontend/src/components/sources/data-explorer-dialog.tsx`
- `frontend/src/components/chat/{chat-workspace.tsx,starter-prompts.tsx}`, `frontend/src/app/globals.css`
- `frontend/src/lib/{api-types.ts,api-client.ts,workspace-meta.mjs,citation-parser.mjs}`, `frontend/ARCHITECTURE.md`
- `backend/app/agent/prompts.py`, `backend/tests/test_agent_graph.py`
- `backend/app/data/qdrant_repo.py`
- `backend/tests/eval/golden_dataset.json`, `backend/scripts/evaluate_system.py`, `backend/tests/test_eval_suite.py`
- `frontend/tests/{config.test.mjs,citation-parser.test.mjs}`
- `scripts/verify-feature.sh`
- `docs/eval_results.json`, `README.md`, `feature_list.json`, `PROGRESS.md`, `session-handoff.md`, `docs/quality-document.md`

## Next Session

- Repository is 100% feature-complete and restartable via `./init.sh`.
