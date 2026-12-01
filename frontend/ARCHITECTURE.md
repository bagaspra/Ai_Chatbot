# Frontend Module Architecture (`frontend/`)

## Responsibility

Interactive web client built with **Next.js 15.5 (App Router, TypeScript)**, **Tailwind CSS**, **shadcn/ui**, and **Recharts** for conversational Bahasa Indonesia data analytics, evidence inspection, and source exploration.

## Internal Structure & Boundaries

- `frontend/src/app/` — App Router entrypoints (`layout.tsx`, `page.tsx`) and modern CSS rules (`globals.css`).
- `frontend/src/components/chat/` — Conversational workspace (`chat-workspace.tsx`), Category A–E starter prompt cards (`starter-prompts.tsx`), IME-safe auto-growing composer (`chat-composer.tsx`), GFM Markdown stream renderer (`markdown-content.tsx`), and desktop/mobile top-layer session history sidebar (`thread-sidebar.tsx`).
- `frontend/src/components/evidence/` — Collapsible **Evidence & Reasoning Trace** (`evidence-trace.tsx`) built on native `<details>` accordions and container-responsive SQL preview tables (`source_file`, `section_title`, `page_or_part`, RRF score).
- `frontend/src/components/charts/` — Dynamic `Recharts` card (`analytics-chart.tsx`) rendering validated `bar`, `line`, and `pie` chart specs emitted by the agent's `generate_chart` tool.
- `frontend/src/components/sources/` — Modal **Data & Knowledge Explorer** (`data-explorer-dialog.tsx`) displaying DuckDB table schemas, date bounds, 5 sample rows, indexed Qdrant document chunks/sections, and live CSV/XLSX/PDF/DOCX/TXT/MD file upload.
- `frontend/src/lib/` — Incremental SSE stream parser & pure turn reducer (`sse-parser.mjs`), shared DTO interfaces (`api-types.ts`), and typed HTTP/SSE client (`api-client.ts`).

## Hard Constraints

- **Client Boundary (`ARCH-004`):** `frontend/` **MUST NOT** contain `DEEPSEEK_API_KEY`, server-side DB drivers, or direct filesystem reads of `data/`. All data flows over FastAPI HTTP/SSE endpoints.
