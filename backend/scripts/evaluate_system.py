"""3-Layer Hybrid Evaluation Suite for the AI-Powered Data Analytics Chatbot (F08).

Implements ADR-005 across the 15-question Golden Dataset (Categories A-E):
  - Layer 1 (Deterministic Data & Tool Match): Tool Recall, SQL Valid Rate, and
    Ground-Truth Fact Match against seeded DuckDB data.
  - Layer 2 (Deterministic IR Retrieval Quality): Hit Rate@3, Hit Rate@5, and MRR
    comparing Dense-only vs Hybrid (Dense + BM25 RRF) in Qdrant Local.
  - Layer 3 (RAGAS-Inspired LLM-as-a-Judge): Faithfulness (0-1) & Answer Completeness
    (0-1) scored by structured `deepseek-chat` over live end-to-end agent turns
    (gracefully falls back to deterministic mode if DEEPSEEK_API_KEY is unset or
    SKIP_LIVE_LLM=1).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage

from backend.app.agent.graph import build_agent_graph
from backend.app.agent.prompts import build_system_prompt, format_docs_block
from backend.app.agent.runtime import (
    AgentRuntime,
    build_deepseek_llm,
    create_agent_runtime,
)
from backend.app.agent.tools import (
    TOOL_QUERY_DATA,
    build_agent_tools,
    run_query_operational_data,
)
from backend.app.core.config import Settings
from backend.app.data.duckdb_repo import DuckDBRepository
from backend.app.data.qdrant_repo import QdrantHybridRepository

DEFAULT_DATASET_PATH = Path("backend/tests/eval/golden_dataset.json")
DEFAULT_REPORT_PATH = Path("docs/eval_results.json")
RAW_CSV_PATH = Path("data/raw/transactions.csv")
RAW_DOCS_DIR = Path("data/raw/docs")

MIN_HYBRID_HIT_RATE_AT_5 = 0.85
MIN_FAITHFULNESS_SCORE = 0.80
MIN_COMPLETENESS_SCORE = 0.80

JUDGE_SYSTEM_PROMPT = """Anda adalah Evaluator Kualitas AI independen (RAGAS-inspired Judge).
Nilai jawaban akhir asisten terhadap pertanyaan pengguna berdasarkan BUKTI ALAT (hasil SQL & kutipan dokumen) yang diberikan.

Kembalikan HANYA objek JSON valid tanpa markdown dengan struktur:
{
  "faithfulness": <float 0.0 sampai 1.0>,
  "completeness": <float 0.0 sampai 1.0>,
  "rationale": "<alasan singkat 1 kalimat>"
}

Pedoman skor:
- faithfulness = 1.0 jika SELURUH angka, metrik, nama entitas, dan klaim prosedur di jawaban akhir didukung oleh BUKTI ALAT (atau riwayat percakapan pada sesi yang sama) tanpa halusinasi. Kurangi skor jika ada angka/klaim yang dikarang.
- completeness = 1.0 jika seluruh bagian pertanyaan dijawab secara jelas dalam Bahasa Indonesia (dan menyertakan rujukan sumber bila pertanyaan berbasis dokumen).
"""


@dataclass(frozen=True)
class RetrievalMetrics:
    """Aggregated Information Retrieval metrics across document queries."""

    mode: str
    query_count: int
    hit_rate_at_3: float
    hit_rate_at_5: float
    mrr: float
    per_query_ranks: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "query_count": self.query_count,
            "hit_rate_at_3": round(self.hit_rate_at_3, 4),
            "hit_rate_at_5": round(self.hit_rate_at_5, 4),
            "mrr": round(self.mrr, 4),
            "per_query_ranks": self.per_query_ranks,
        }


def load_golden_dataset(path: Path = DEFAULT_DATASET_PATH) -> dict[str, Any]:
    """Load and validate the 15-question Golden Dataset JSON."""
    data = json.loads(path.read_text(encoding="utf-8"))
    questions = data.get("questions", [])
    if len(questions) != 15:
        raise ValueError(f"Expected 15 golden questions, got {len(questions)}")
    return data


def check_fact_groups(text: str, expected_fact_groups: list[list[str]]) -> tuple[bool, list[str]]:
    """Verify every expected fact group has at least one matching variant in `text`."""
    haystack = text.lower()
    missing: list[str] = []
    for variants in expected_fact_groups:
        if not any(v.lower() in haystack for v in variants):
            missing.append(" / ".join(variants))
    return (len(missing) == 0, missing)


def compute_ir_metrics(
    qdrant_repo: QdrantHybridRepository,
    questions: list[dict[str, Any]],
    mode: Literal["dense", "hybrid"],
) -> RetrievalMetrics:
    """Compute Hit Rate@3, Hit Rate@5, and MRR for document-bearing questions."""
    doc_items = [q for q in questions if "expected_doc" in q and "retrieval_query" in q]
    hits_at_3 = 0
    hits_at_5 = 0
    reciprocal_ranks: list[float] = []
    per_query_ranks: dict[str, int] = {}

    for item in doc_items:
        qid = str(item["id"])
        query_text = str(item["retrieval_query"])
        target_source = str(item["expected_doc"]["source_file"])
        must_contain = str(item["expected_doc"].get("must_contain", "")).lower()

        chunks = qdrant_repo.search(query_text, top_k=5, mode=mode)
        found_rank = 0
        for idx, chunk in enumerate(chunks, start=1):
            source_ok = chunk.source_file == target_source
            keyword_ok = (not must_contain) or (must_contain in chunk.text.lower())
            if source_ok and keyword_ok:
                found_rank = idx
                break

        per_query_ranks[qid] = found_rank
        if 1 <= found_rank <= 3:
            hits_at_3 += 1
        if 1 <= found_rank <= 5:
            hits_at_5 += 1
            reciprocal_ranks.append(1.0 / found_rank)
        else:
            reciprocal_ranks.append(0.0)

    total = max(len(doc_items), 1)
    return RetrievalMetrics(
        mode=mode,
        query_count=len(doc_items),
        hit_rate_at_3=hits_at_3 / total,
        hit_rate_at_5=hits_at_5 / total,
        mrr=sum(reciprocal_ranks) / total,
        per_query_ranks=per_query_ranks,
    )


def evaluate_deterministic_sql_and_ir(
    duck_repo: DuckDBRepository,
    qdrant_repo: QdrantHybridRepository,
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Run Layer 1 reference SQL fact verification and Layer 2 Dense vs Hybrid IR ablation."""
    sql_items = [q for q in questions if "reference_sql" in q]
    sql_valid = 0
    sql_fact_matched = 0
    per_sql: dict[str, dict[str, Any]] = {}

    for item in sql_items:
        qid = str(item["id"])
        content_json, artifact = run_query_operational_data(
            duck_repo,
            str(item["reference_sql"]),
            f"Eval {qid}",
        )
        ok = bool(artifact.get("ok"))
        if ok:
            sql_valid += 1

        # Match expected facts against serialized SQL result + retrieved doc text if hybrid E item
        combined_evidence = content_json
        if "expected_doc" in item and "retrieval_query" in item:
            top_chunks = qdrant_repo.search(str(item["retrieval_query"]), top_k=3, mode="hybrid")
            combined_evidence += " " + " ".join(c.text for c in top_chunks)

        matched, missing = check_fact_groups(combined_evidence, item.get("expected_facts", []))
        if matched:
            sql_fact_matched += 1
        per_sql[qid] = {
            "sql_ok": ok,
            "fact_match": matched,
            "missing_facts": missing,
            "row_count": artifact.get("row_count", 0),
        }

    dense_ir = compute_ir_metrics(qdrant_repo, questions, mode="dense")
    hybrid_ir = compute_ir_metrics(qdrant_repo, questions, mode="hybrid")

    total_sql = max(len(sql_items), 1)
    return {
        "sql_question_count": len(sql_items),
        "reference_sql_valid_rate": round(sql_valid / total_sql, 4),
        "reference_ground_truth_match_rate": round(sql_fact_matched / total_sql, 4),
        "per_sql": per_sql,
        "ir_dense": dense_ir.to_dict(),
        "ir_hybrid": hybrid_ir.to_dict(),
        "mrr_lift_hybrid_vs_dense": round(hybrid_ir.mrr - dense_ir.mrr, 4),
    }


def _extract_turn_slice(messages: list[Any]) -> tuple[str, list[ToolMessage], list[ToolMessage]]:
    """Return `(final_answer, current_turn_tool_msgs, all_thread_tool_msgs)`."""
    last_human_idx = 0
    for idx in range(len(messages) - 1, -1, -1):
        if isinstance(messages[idx], HumanMessage):
            last_human_idx = idx
            break
    turn_msgs = messages[last_human_idx + 1 :]
    turn_tool_msgs = [m for m in turn_msgs if isinstance(m, ToolMessage)]
    all_tool_msgs = [m for m in messages if isinstance(m, ToolMessage)]
    final_ai = next(
        (
            str(m.content)
            for m in reversed(turn_msgs)
            if isinstance(m, AIMessage) and not m.tool_calls
        ),
        "",
    )
    return final_ai, turn_tool_msgs, all_tool_msgs


def _parse_judge_json(raw_text: str) -> dict[str, Any]:
    """Parse structured JSON returned by the `deepseek-chat` judge."""
    cleaned = raw_text.strip()
    fence_match = re.search(r"\{[\s\S]*\}", cleaned)
    if fence_match:
        cleaned = fence_match.group(0)
    parsed = json.loads(cleaned)
    return {
        "faithfulness": max(0.0, min(1.0, float(parsed.get("faithfulness", 0.0)))),
        "completeness": max(0.0, min(1.0, float(parsed.get("completeness", 0.0)))),
        "rationale": str(parsed.get("rationale", "")),
    }


def run_live_agent_and_judge(
    settings: Settings,
    duck_repo: DuckDBRepository,
    qdrant_repo: QdrantHybridRepository,
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Execute all 15 questions through live `deepseek-chat` ReAct agent + LLM Judge."""
    schema_context = duck_repo.format_schema_for_prompt()
    docs_context = format_docs_block(qdrant_repo.list_sources())
    system_prompt = build_system_prompt(
        schema_block=schema_context,
        docs_block=docs_context,
    )
    tools = build_agent_tools(duck_repo, qdrant_repo)
    llm = build_deepseek_llm(settings, streaming=False)
    stateless_graph = build_agent_graph(
        llm=llm,
        tools=tools,
        system_prompt=system_prompt,
        checkpointer=None,
    )

    raw_outcomes: dict[str, dict[str, Any]] = {}
    independent = [q for q in questions if q["category"] != "E"]
    chained_e = [q for q in questions if q["category"] == "E"]

    def _run_independent(item: dict[str, Any]) -> tuple[str, dict[str, Any]]:
        qid = str(item["id"])
        t0 = time.perf_counter()
        state = stateless_graph.invoke({"messages": [HumanMessage(content=str(item["question"]))]})
        latency_ms = round((time.perf_counter() - t0) * 1000)
        answer, turn_tools, all_tools = _extract_turn_slice(list(state["messages"]))
        return qid, {
            "item": item,
            "answer": answer,
            "tool_msgs": turn_tools,
            "all_tool_msgs": all_tools,
            "latency_ms": latency_ms,
        }

    with ThreadPoolExecutor(max_workers=4) as pool:
        for qid, res in pool.map(_run_independent, independent):
            raw_outcomes[qid] = res

    # Run Category E multi-turn chain strictly in order on shared SqliteSaver thread
    with tempfile.TemporaryDirectory(prefix="eval_ckpt_") as tmp_dir:
        ckpt_path = Path(tmp_dir) / "eval_checkpoints.sqlite"
        runtime: AgentRuntime = create_agent_runtime(
            settings=settings,
            llm=llm,
            duck_repo=duck_repo,
            qdrant_repo=qdrant_repo,
            checkpoint_path=ckpt_path,
        )
        try:
            for item in chained_e:
                qid = str(item["id"])
                t0 = time.perf_counter()
                state = runtime.invoke_turn(str(item["question"]), str(item["thread_id"]))
                latency_ms = round((time.perf_counter() - t0) * 1000)
                answer, turn_tools, all_tools = _extract_turn_slice(list(state["messages"]))
                raw_outcomes[qid] = {
                    "item": item,
                    "answer": answer,
                    "tool_msgs": turn_tools,
                    "all_tool_msgs": all_tools,
                    "latency_ms": latency_ms,
                }
        finally:
            runtime.close()

    # Score Layer 1 (live agent tool recall, SQL valid rate, fact match) + Layer 3 (LLM Judge)
    judge_llm = build_deepseek_llm(settings, streaming=False)

    def _score_question(item: dict[str, Any]) -> dict[str, Any]:
        qid = str(item["id"])
        outcome = raw_outcomes[qid]
        answer: str = outcome["answer"]
        tool_msgs: list[ToolMessage] = outcome["tool_msgs"]

        called_tools = {m.name for m in tool_msgs if m.name}
        expected_tools = set(item.get("expected_tools", []))
        tool_recall = (
            len(expected_tools & called_tools) / len(expected_tools)
            if expected_tools
            else 1.0
        )

        sql_calls = [m for m in tool_msgs if m.name == TOOL_QUERY_DATA]
        sql_ok_calls = [
            m
            for m in sql_calls
            if isinstance(m.artifact, dict) and m.artifact.get("ok") is True
        ]
        # A turn's SQL is valid if no SQL was needed or at least one SQL query succeeded cleanly
        sql_turn_valid = (len(sql_calls) == 0) or (len(sql_ok_calls) >= 1)

        fact_match, missing_facts = check_fact_groups(answer, item.get("expected_facts", []))

        all_tool_msgs: list[ToolMessage] = outcome["all_tool_msgs"]
        evidence_snippets: list[str] = [
            f"[Konteks Skema & Dokumen Sistem]:\n{schema_context}\n{docs_context}"
        ]
        for m in all_tool_msgs:
            evidence_snippets.append(f"[{m.name}]: {str(m.content)}")
        evidence_block = "\n\n".join(evidence_snippets)

        judge_prompt = (
            f"PERTANYAAN PENGGUNA ({qid} - Kategori {item['category']}):\n{item['question']}\n\n"
            f"BUKTI ALAT YANG DIEKSEKUSI:\n{evidence_block}\n\n"
            f"JAWABAN AKHIR ASISTEN:\n{answer}"
        )
        judge_resp = judge_llm.invoke(
            [
                SystemMessage(content=JUDGE_SYSTEM_PROMPT),
                HumanMessage(content=judge_prompt),
            ]
        )
        judge_scores = _parse_judge_json(str(judge_resp.content))

        return {
            "id": qid,
            "category": item["category"],
            "called_tools": sorted(called_tools),
            "expected_tools": sorted(expected_tools),
            "tool_recall": round(tool_recall, 4),
            "sql_valid": sql_turn_valid,
            "fact_match": fact_match,
            "missing_facts": missing_facts,
            "faithfulness": judge_scores["faithfulness"],
            "completeness": judge_scores["completeness"],
            "judge_rationale": judge_scores["rationale"],
            "latency_ms": outcome["latency_ms"],
            "answer_preview": answer[:260] + ("…" if len(answer) > 260 else ""),
        }

    with ThreadPoolExecutor(max_workers=5) as judge_pool:
        scored_items = list(judge_pool.map(_score_question, questions))

    n = len(scored_items)
    avg_tool_recall = sum(x["tool_recall"] for x in scored_items) / n
    sql_valid_rate = sum(1 for x in scored_items if x["sql_valid"]) / n
    fact_match_rate = sum(1 for x in scored_items if x["fact_match"]) / n
    avg_faithfulness = sum(x["faithfulness"] for x in scored_items) / n
    avg_completeness = sum(x["completeness"] for x in scored_items) / n

    by_category: dict[str, dict[str, float]] = {}
    for cat in ("A", "B", "C", "D", "E"):
        cat_rows = [x for x in scored_items if x["category"] == cat]
        cn = max(len(cat_rows), 1)
        by_category[cat] = {
            "tool_recall": round(sum(x["tool_recall"] for x in cat_rows) / cn, 4),
            "fact_match_rate": round(sum(1 for x in cat_rows if x["fact_match"]) / cn, 4),
            "faithfulness": round(sum(x["faithfulness"] for x in cat_rows) / cn, 4),
            "completeness": round(sum(x["completeness"] for x in cat_rows) / cn, 4),
        }

    return {
        "question_count": n,
        "live_tool_recall": round(avg_tool_recall, 4),
        "live_sql_valid_rate": round(sql_valid_rate, 4),
        "live_fact_match_rate": round(fact_match_rate, 4),
        "avg_faithfulness": round(avg_faithfulness, 4),
        "avg_completeness": round(avg_completeness, 4),
        "by_category": by_category,
        "questions": scored_items,
    }


def run_evaluation(
    mode: Literal["deterministic", "full"] = "deterministic",
    dataset_path: Path = DEFAULT_DATASET_PATH,
    output_path: Path | None = None,
) -> dict[str, Any]:
    """Execute the 3-Layer Hybrid Evaluation pipeline and return the structured report."""
    dataset = load_golden_dataset(dataset_path)
    questions: list[dict[str, Any]] = dataset["questions"]
    settings = Settings()

    with tempfile.TemporaryDirectory(prefix="eval_stores_") as tmp_dir:
        duck_repo = DuckDBRepository(Path(tmp_dir) / "eval.duckdb")
        duck_repo.ingest_csv(RAW_CSV_PATH, table_name="transactions")

        with QdrantHybridRepository(storage_path=None) as qdrant_repo:
            qdrant_repo.ingest_directory(RAW_DOCS_DIR)

            deterministic_summary = evaluate_deterministic_sql_and_ir(
                duck_repo=duck_repo,
                qdrant_repo=qdrant_repo,
                questions=questions,
            )

            effective_mode = mode
            live_summary: dict[str, Any] | None = None
            if mode == "full":
                if not settings.llm_configured or os.getenv("SKIP_LIVE_LLM") == "1":
                    effective_mode = "deterministic"
                else:
                    live_summary = run_live_agent_and_judge(
                        settings=settings,
                        duck_repo=duck_repo,
                        qdrant_repo=qdrant_repo,
                        questions=questions,
                    )

    report: dict[str, Any] = {
        "benchmark_name": dataset["benchmark_name"],
        "version": dataset["version"],
        "evaluated_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "requested_mode": mode,
        "effective_mode": effective_mode,
        "deterministic": deterministic_summary,
        "live_end_to_end": live_summary,
    }

    if output_path is not None:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    return report


def _enforce_quality_gates(report: dict[str, Any]) -> None:
    """Raise SystemExit(1) if any mandatory 3-Layer threshold fails."""
    det = report["deterministic"]
    if det["reference_sql_valid_rate"] < 1.0:
        raise SystemExit(
            f"[FAIL] Reference SQL Valid Rate {det['reference_sql_valid_rate']:.2%} < 100%"
        )
    if det["reference_ground_truth_match_rate"] < 1.0:
        raise SystemExit(
            f"[FAIL] Reference Ground-Truth Fact Match {det['reference_ground_truth_match_rate']:.2%} < 100%"
        )
    hybrid_hr5 = det["ir_hybrid"]["hit_rate_at_5"]
    if hybrid_hr5 < MIN_HYBRID_HIT_RATE_AT_5:
        raise SystemExit(
            f"[FAIL] Hybrid Hit Rate@5 {hybrid_hr5:.2%} < {MIN_HYBRID_HIT_RATE_AT_5:.2%}"
        )

    live = report.get("live_end_to_end")
    if live is not None:
        if live["avg_faithfulness"] < MIN_FAITHFULNESS_SCORE:
            raise SystemExit(
                f"[FAIL] Live Faithfulness {live['avg_faithfulness']:.2f} < {MIN_FAITHFULNESS_SCORE:.2f}"
            )
        if live["avg_completeness"] < MIN_COMPLETENESS_SCORE:
            raise SystemExit(
                f"[FAIL] Live Completeness {live['avg_completeness']:.2f} < {MIN_COMPLETENESS_SCORE:.2f}"
            )


def _print_summary(report: dict[str, Any]) -> None:
    det = report["deterministic"]
    dense = det["ir_dense"]
    hybrid = det["ir_hybrid"]
    print("=" * 68)
    print(f"  {report['benchmark_name']} (mode={report['effective_mode']})")
    print("=" * 68)
    print(
        f"[Layer 1 - Deterministic SQL] Valid Rate: {det['reference_sql_valid_rate']:.1%} | "
        f"Ground-Truth Match: {det['reference_ground_truth_match_rate']:.1%}"
    )
    print(
        f"[Layer 2 - Qdrant IR Dense ] Hit@3: {dense['hit_rate_at_3']:.1%} | "
        f"Hit@5: {dense['hit_rate_at_5']:.1%} | MRR: {dense['mrr']:.4f}"
    )
    print(
        f"[Layer 2 - Qdrant IR Hybrid] Hit@3: {hybrid['hit_rate_at_3']:.1%} | "
        f"Hit@5: {hybrid['hit_rate_at_5']:.1%} | MRR: {hybrid['mrr']:.4f} "
        f"(+{det['mrr_lift_hybrid_vs_dense']:.4f} MRR lift)"
    )

    live = report.get("live_end_to_end")
    if live is not None:
        print("-" * 68)
        print(
            f"[Live Agent Routing & Facts] Tool Recall: {live['live_tool_recall']:.1%} | "
            f"SQL Valid: {live['live_sql_valid_rate']:.1%} | "
            f"Fact Match: {live['live_fact_match_rate']:.1%}"
        )
        print(
            f"[Layer 3 - DeepSeek Judge  ] Faithfulness: {live['avg_faithfulness']:.3f} | "
            f"Completeness: {live['avg_completeness']:.3f}"
        )
    print("=" * 68)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run the 3-Layer Hybrid Evaluation Suite across Categories A-E."
    )
    parser.add_argument(
        "--mode",
        choices=("deterministic", "full"),
        default="deterministic",
        help="Evaluation mode: 'deterministic' (no LLM calls) or 'full' (live DeepSeek + Judge).",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help="Path to Golden Dataset JSON.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional JSON output path (defaults to docs/eval_results.json when --mode full).",
    )
    args = parser.parse_args()

    resolved_output = args.output
    if resolved_output is None and args.mode == "full":
        resolved_output = DEFAULT_REPORT_PATH

    report = run_evaluation(
        mode=args.mode,
        dataset_path=args.dataset,
        output_path=resolved_output,
    )
    _print_summary(report)
    _enforce_quality_gates(report)


if __name__ == "__main__":
    main()
