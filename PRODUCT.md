# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Business & Operational Analysts**: Investigate payment gateway transactions, track monthly trends, diagnose failure spikes, and look up standard operating procedures (SOPs) and incident reports in Bahasa Indonesia.
- **Technical Interviewers (Live Demo Evaluators)**: Evaluate system architecture, zero-hallucination evidence grounding, multi-step root-cause analysis (Categories A–E), and quantitative evaluation rigor during a live walkthrough.

Both audiences are equally prioritized: the product must support fast, trustworthy daily operational investigation while making its reasoning, SQL queries, and document citations immediately auditable in a live demo.

## Product Purpose

**Neural Operational Analytics Chatbot** enables business and operational teams to query structured operational data, search unstructured SOP and incident documents, visualize trends inline, and perform cross-source root-cause analysis in Bahasa Indonesia.

Success means every analytical metric is backed by an executed read-only SQL query, every SOP/policy answer cites its exact source document and section/page, and users can seamlessly move from high-level exploration to multi-turn root-cause synthesis in one conversation.

## Positioning

Unlike binary SQL-vs-RAG routers or heavy multi-agent swarms that require external database infrastructure, this system uses a **zero-infra modular monolith** with a **single cyclic LangGraph ReAct agent (`agent <-> tools`)** uniting:
- **Read-only DuckDB OLAP SQL** (`read_only=True`, `SELECT`/`WITH`-only, `LIMIT 50`) for deterministic operational metrics.
- **100% Local Hybrid RAG** (`FastEmbed` multilingual dense + `Qdrant/bm25` sparse with Reciprocal Rank Fusion) in Qdrant Local, preserving exact technical error codes (`GW_TIMEOUT_504`, `SOP-OPS-014`) alongside Bahasa Indonesia semantics.
- **Transparent Evidence Grounding**: Every assistant response exposes a **Collapsible SQL & Document Citation Evidence Drawer** and inline **Recharts** visualizations (`bar`, `line`, `pie`).

## Operating Context

- **Core Investigation Workflows (Categories A–E)**:
  - **A. Data Exploration**: Transaction counts, nominal IDR values, status distributions, channel rankings.
  - **B. Trend & Comparison**: Month-over-Month comparisons, 3-month success rates, category shifts with inline charts.
  - **C. Problem Investigation**: Multi-step SQL drill-down into failure rate spikes by channel, provider, error code, and date.
  - **D. Document-based SOP**: Failure handling procedures, Auto-Reversal vs Manual Refund rules, SLA targets with source citations.
  - **E. Follow-up & Synthesis**: Multi-turn chained questions combining SQL numbers with incident reports and SOP compliance via `SqliteSaver` thread memory.
- **Supporting Workflows**:
  - **Data & Knowledge Explorer**: Inspect DuckDB table schemas, date bounds, 5 sample rows, and Qdrant indexed document chunks, plus live upload of `.csv`, `.xlsx`, `.pdf`, `.docx`, `.txt`, and `.md` files.
  - **Starter Prompts & Thread History**: Category A–E starter prompts for instant onboarding/demo and persistent thread switching.

## Capabilities and Constraints

- **Language Commitment**: Bahasa Indonesia UI and copy, paired with standard English technical terms (e.g., `SQL`, `SOP`, `SLA`, `Recharts`, `MRR`).
- **Core Trust Mechanism (Non-Negotiable)**: Preserve the **Collapsible SQL & Document Citation Evidence Drawer** on assistant messages so every claim is auditable.
- **Architectural & Guardrail Constraints**:
  - Single ReAct `StateGraph` (`agent <-> tools`) with 3 orthogonal tools (`query_operational_data`, `search_operational_docs`, `generate_chart`).
  - Read-only DuckDB SQL execution (`read_only=True`, `SELECT`/`WITH`-only, max 50 rows).
  - Local `FastEmbed` embeddings only (DeepSeek API is chat-only).
  - Strict layer boundaries (`frontend` -> `api` -> `agent` -> `data`).
- **Input & Viewport Support**: IME-safe auto-growing chat composer; `light dark` color scheme support (`frontend/src/app/layout.tsx`).

## Brand Commitments

- **Product Name**: Neural Operational Analytics Chatbot (Technical Test — AI Engineer, PT Neural Technologies Indonesia).
- **Language Tag**: `html lang="id"`.

## Evidence on Hand

- **Seeded Structured Dataset**: `15,200` deterministic payment gateway transaction rows (`.csv` and `.xlsx`) loaded into DuckDB.
- **Seeded Unstructured Knowledge**: 3 Bahasa Indonesia operational/SOP/incident documents (`.pdf`, `.docx`, `.txt`) indexed in Qdrant Local.
- **3-Layer Hybrid Evaluation Results** (`docs/eval_results.json`, 15-question Bahasa Indonesia Golden Dataset in `backend/tests/eval/golden_dataset.json`):
  - Reference SQL Valid Rate: `100.0%` (`11/11`); Ground-Truth Match: `100.0%` (`11/11`).
  - Qdrant Hybrid (Dense + BM25 RRF): `100.0%` Hit Rate@5, `0.9167` MRR (`+0.0278` over Dense-only).
  - Live End-to-End (`deepseek-chat`): `100.0%` SQL Valid (`15/15`), `100.0%` Ground-Truth Fact Match (`15/15`), `1.000` Faithfulness, `1.000` Answer Completeness.

## Product Principles

1. **Verifiable Over Plausible**: Never present an operational metric or SOP rule without an inspectable SQL query or document citation in the evidence drawer.
2. **Clarity for Daily Work, Transparency for Demos**: Keep the workspace uncluttered for daily analysis while making reasoning traces, tool calls, and data sources one click away.
3. **Bahasa Indonesia First, Technical Precision Intact**: Write natural Bahasa Indonesia for operational users while preserving standard English engineering and analytics terminology.
4. **Zero-Infra Simplicity**: Keep the entire stack runnable locally without external database daemons or unnecessary orchestration layers.
