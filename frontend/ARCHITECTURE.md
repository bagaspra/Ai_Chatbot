# Frontend Module Architecture (`frontend/`)

## Responsibility

Interactive web client built with **Next.js (App Router, TypeScript)**, **Tailwind CSS**, **shadcn/ui**, and **Recharts** for conversational data analytics, evidence inspection, and source exploration.

## Internal Structure & Boundaries

- `frontend/src/app/` — App Router entrypoints and layout.
- `frontend/src/components/chat/` — Conversational workspace, starter prompt cards (Question Categories A–E), Markdown stream renderer, and thread history sidebar.
- `frontend/src/components/evidence/` — Collapsible **Evidence & Reasoning Trace** drawer displaying exact executed SQL queries, result previews, and cited document excerpts (`source_file`, `section_title`, `page_or_part`).
- `frontend/src/components/charts/` — Dynamic `Recharts` card rendering `bar`, `line`, and `pie` chart specs emitted by the agent's `generate_chart` tool.
- `frontend/src/components/sources/` — Data & Knowledge Explorer drawer (table schema, sample rows, indexed documents, and file upload).
- `frontend/src/lib/` — Typed SSE stream client (`fetch` + `ReadableStream` parser) and shared API DTO types matching `docs/architecture.md`.

## Hard Constraints

- **Client Boundary:** `frontend/` **MUST NOT** contain `DEEPSEEK_API_KEY`, server-side DB drivers, or direct filesystem reads of `data/`. All data flows over FastAPI HTTP/SSE endpoints.
