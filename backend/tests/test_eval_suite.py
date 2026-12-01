"""Unit tests for the 3-Layer Hybrid Evaluation Suite and Golden Dataset (F08)."""

from __future__ import annotations

from collections import Counter

from backend.scripts.evaluate_system import (
    check_fact_groups,
    evaluate_deterministic_sql_and_ir,
    load_golden_dataset,
)


def test_golden_dataset_has_three_questions_per_category_a_through_e() -> None:
    dataset = load_golden_dataset()
    questions = dataset["questions"]
    assert len(questions) == 15

    counts = Counter(q["category"] for q in questions)
    assert counts == {"A": 3, "B": 3, "C": 3, "D": 3, "E": 3}

    # Category E uses a shared multi-turn thread_id
    e_threads = {q["thread_id"] for q in questions if q["category"] == "E"}
    assert len(e_threads) == 1


def test_check_fact_groups_handles_indonesian_and_english_number_formats() -> None:
    ok, missing = check_fact_groups(
        "Total transaksi mencapai 4.100 dengan failure rate 7,54%.",
        [["4100", "4.100", "4,100"], ["7.54", "7,54"]],
    )
    assert ok is True
    assert missing == []

    ok_bad, missing_bad = check_fact_groups("Total transaksi 3.900.", [["4100", "4.100"]])
    assert ok_bad is False
    assert len(missing_bad) == 1


def test_deterministic_sql_and_hybrid_ir_ablation(
    seeded_duck_repo, seeded_qdrant_repo
) -> None:
    dataset = load_golden_dataset()
    summary = evaluate_deterministic_sql_and_ir(
        duck_repo=seeded_duck_repo,
        qdrant_repo=seeded_qdrant_repo,
        questions=dataset["questions"],
    )
    assert summary["reference_sql_valid_rate"] == 1.0
    assert summary["reference_ground_truth_match_rate"] == 1.0
    assert summary["ir_hybrid"]["hit_rate_at_5"] >= 0.85
    assert summary["ir_hybrid"]["mrr"] >= summary["ir_dense"]["mrr"]
