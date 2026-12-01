# AGENTS.md — AI-Powered Data Analytics Chatbot

## Overview

This repository implements an **AI-Powered Data Analytics Chatbot** (Technical Test — AI Engineer, PT Neural Technologies Indonesia) that enables business and operational teams to query structured operational data, search unstructured SOP/incident documents, and perform multi-step root-cause investigations in Bahasa Indonesia.
The system uses a zero-infra modular monolith architecture: **Next.js (React, Tailwind CSS, shadcn/ui, Recharts)** frontend streaming via SSE from a **FastAPI** backend powered by a **Thin LangGraph (`StateGraph`)** single ReAct agent, **DeepSeek API (`deepseek-chat`)**, **DuckDB** (OLAP SQL), and **Qdrant Local + FastEmbed** (Multilingual Dense + BM25 Hybrid RAG).

## Startup Workflow (Clock-in)

Before writing code or before touching any module at session start:

1. **Confirm working directory** and inspect repo state (`git status`, `git log --oneline -5`).
2. **Read `PROGRESS.md`** (and `session-handoff.md` if present) to check current state, blockers, and next steps.
3. **Read topic docs** linked in `docs/`: see [Architecture](docs/architecture.md), [Quality Document](docs/quality-document.md), and `DECISIONS.md`.
4. **Run `./init.sh` (or `make check`)** to confirm a green baseline before touching application code. If baseline verification fails, fix it first.
5. **Read `feature_list.json`** and review `templates/sprint-contract.md` before starting work on the single active feature.

## Hard Constraints (MUST / MUST NOT)

- **Single ReAct Agent Only**: You **MUST** implement a single cyclic LangGraph `StateGraph` (`agent <-> tools`) with 3 orthogonal tools (`query_operational_data`, `search_operational_docs`, `generate_chart`); you **MUST NOT** use a binary SQL-vs-RAG router or multi-agent swarm (`why:` Category C & E investigation requires combining SQL drill-down and document citations in a single turn without multi-agent latency).
- **Local Hybrid Embeddings Only**: You **MUST** use `FastEmbed` (multilingual dense + BM25 sparse) with Qdrant Local for document retrieval; you **MUST NOT** call a DeepSeek `/embeddings` endpoint (`why:` official DeepSeek API only serves chat completions, not embeddings).
- **Read-Only Analytical SQL Guardrail**: Agent SQL execution **MUST** connect to DuckDB with `read_only=True`, reject non-`SELECT`/`WITH` statements, and cap returned rows (max 50 rows) (`why:` prevents destructive SQL side effects and LLM context-window overflow).
- **Evidence Grounding**: Every analytical metric **MUST** come from executed DuckDB queries and every SOP/policy answer **MUST** cite `source_file` and section/page metadata streamed to the UI trace (`why:` zero-hallucination requirement for live user interview demo).
- **Secret Hygiene**: You **MUST NOT** commit `.env`, `DEEPSEEK_API_KEY`, runtime `.harness/traces/traces.jsonl`, or generated local DB binaries if excluded (`why:` GitHub repository is submitted directly to interviewers).
- **Documentation Staleness Rule**: Update docs in the same commit as the code change — no stale documentation (`why:` keeps `AGENTS.md`, `DECISIONS.md`, and `docs/architecture.md` trustworthy across agent sessions).
- **Commit Atomicity & Why-First Messages**: One logical operation per commit; the repo must be in a consistent state after every commit. Write commit messages that explain **WHY** the change was made, not just what changed (`source:` harness ACID durability & atomicity standard).

## Scope & Feature List Rules (WIP = 1)

- **One feature at a time (`WIP=1`)**: Only one feature in `feature_list.json` may have `state="active"` (`status="in_progress"`) at a time. Complete and verify it before activating the next.
- **Stay in scope**: Do not modify files, refactor modules, or add abstractions unrelated to the active feature. Avoid over-engineering (no Kafka, Celery, Redis, Docker-mandatory DBs, or legacy LangChain chains).
- **Feature granularity**: Each feature must be completable in one session. If a feature spans multiple sessions, split it in `feature_list.json` first.
- **State machine**: Features transition strictly via `not_started -> active -> passing` (no skipping states). Track `dependencies` and `status` explicitly.
- **Pass-state gating**: Never set `state` to `passing` directly by hand — run `make verify-feature F=<id>` (wrapping `scripts/verify-feature.sh`) so Verification Evidence (command and output) is recorded automatically.

## Architecture Boundaries

- **Layer dependency direction**: `frontend/ (Next.js UI)` -> `backend/app/api/ (FastAPI REST & SSE)` -> `backend/app/agent/ (LangGraph StateGraph & Tools)` -> `backend/app/data/ (DuckDB & Qdrant Repositories)`.
- **Boundary invariants**: Frontend code **MUST NOT** access DuckDB/Qdrant or LLM keys directly; FastAPI routes **MUST NOT** contain raw SQL or embedding logic; storage repositories **MUST NOT** import LangGraph or FastAPI modules.
- **Automated enforcement**: `make check-arch` runs `scripts/check-arch.sh` against `.harness/arch-rules.json`. Every new error category caught in code review becomes a rule in `.harness/arch-rules.json`.
- **Cross-component E2E rule**: Layer 3 (`make e2e`) is required when changes cross component or domain boundaries (e.g., SSE payload contract between FastAPI and Next.js).

## State Files & Knowledge Routing

- `feature_list.json` — Feature backlog, dependencies, status/state, multi-layer verification commands, and Verification Evidence.
- `PROGRESS.md` (`progress.md`) — Cross-session state log (`Current State`, `In Progress`, `Next Steps`, `Blockers`).
- `session-handoff.md` — Structured handoff template (`Last Updated`, `Current Objective`, `Files`, `Blockers`, `Recommended Next Step`).
- `DECISIONS.md` — Architectural Decision Records (ADR) explaining system design trade-offs.
- `init.sh` & `Makefile` — Reproducible startup, verification, and lifecycle entrypoint commands.
- [docs/architecture.md](docs/architecture.md) — Detailed data flow, schema grounding, SSE event contract, and component specs (`backend/ARCHITECTURE.md`, `frontend/ARCHITECTURE.md`).
- [docs/quality-document.md](docs/quality-document.md) — Module health grades (`A/B/C/D`) across correctness, architecture, tests, and observability.

## Tools & MCP Permissions

- **Permitted local capabilities**: File read/write within workspace, local Python (`pytest`, `ruff`, `uvicorn`) and Node.js (`npm`, `tsc`, `next`) commands, and read-only inspection of `data/`.
- **External network scope**: Outbound HTTPS calls at runtime are restricted to `https://api.deepseek.com` (LLM chat/tool-calling) and initial package/model downloads (`FastEmbed` ONNX weights). If MCP tools (such as `codegraph`) are configured in `.mcp.json` or `.claude/settings.json`, use read-only exploration first before broad file scans.

## Verification Commands & Three-Layer Model

The repo is in a consistent state when `make check` (or `./init.sh`) exits `0` and all tests pass.

```bash
./init.sh                         # Fast bootstrap + baseline verification (set -e)
make check                        # Full verification pipeline (lint + typecheck + pytest + frontend build + check-arch)
make test                         # Backend pytest + Frontend unit tests
make check-arch                   # Enforce architectural rules in .harness/arch-rules.json
make e2e                          # End-to-end API + SSE + retrieval integration suite
make verify-feature F=F01         # Run 3-layer gate and record Verification Evidence
```

Follow the **Three-Layer Verification Model** strictly in order (**do not proceed to Layer N+1 if Layer N fails**):
- **Layer 1 (Syntax & Static Checks)**: Python compile/lint (`ruff` / `compileall`) and TypeScript check (`npm run check` / `tsc --noEmit`).
- **Layer 2 (Runtime Behavior & Unit Tests)**: `pytest` for DuckDB read-only guardrails, Qdrant hybrid retrieval, and tool schemas; verify runtime signals (app startup reaches ready state, side effects and file operations are clean, no debug artifacts remain).
- **Layer 3 (System Confirmation / End-to-End Verification)**: Full FastAPI SSE + LangGraph tool-calling flow and Next.js build/integration check.

## Observability & Quality Rubric

- Draft or confirm scope against `templates/sprint-contract.md` before implementing non-trivial features.
- Collect runtime session events via `scripts/session-trace.sh` (`make session-start` / `make session-end`).
- Score each completed feature against `templates/evaluator-rubric.md` — every scoring dimension must reach grade **A or B** (passing threshold) before closure.

## Definition of Done

A feature is done only when **ALL** of the following are true (based on runtime evidence, not when code is written):

- [ ] Target behavior is implemented within scope (`WIP=1`) and all layers pass in order (Layer 1 -> Layer 2 -> Layer 3).
- [ ] `./init.sh` and `make check` exit `0` with Verification Evidence (command and output) recorded in `feature_list.json` and `PROGRESS.md`.
- [ ] Documentation (`docs/architecture.md`, `DECISIONS.md`, `docs/quality-document.md`) is updated in the same commit if behavior or boundaries changed.
- [ ] Repository remains clean and immediately restartable from `./init.sh`.

## End of Session (Clock-out & Clean State Protocol)

If running low on context, **do NOT rush to finish** — stop, skip no verification gates, update `PROGRESS.md` and `session-handoff.md`, and commit a clean checkpoint.

Before closing or ending any session:

1. **Immediate cleanup**: Remove temporary scripts, stray `console.log`/`print` debug artifacts, and unreferenced scratch files (complemented by a periodic full-system sweep for structural drift).
2. **Run clean-state check**: Execute `make clean-check` (`scripts/clean-state-check.sh` against `templates/clean-state-checklist.md`) and `./init.sh` to confirm build & tests pass.
3. **Update state & quality logs**: Update `PROGRESS.md` (`Current State` commit hash + test status, `Next Steps`), `session-handoff.md`, and module grades (`A/B/C/D`) in `docs/quality-document.md`.
4. **Commit atomically**: Commit code and state files together so the next session has a clean, restartable baseline.
