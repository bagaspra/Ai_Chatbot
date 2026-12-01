"""Unit tests for DuckDBRepository ingestion, schema grounding, and read-only SQL guardrails."""

from pathlib import Path

import pytest

from backend.app.data.duckdb_repo import (
    MAX_RETURNED_ROWS,
    DuckDBRepository,
    SQLGuardrailError,
    validate_read_only_sql,
)

RAW_DATA_DIR = Path("data/raw")


@pytest.fixture(scope="module")
def seeded_repo(tmp_path_factory: pytest.TempPathFactory) -> DuckDBRepository:
    """Create a module-scoped DuckDB loaded from seeded CSV and XLSX files."""
    db_dir = tmp_path_factory.mktemp("duckdb_repo_tests")
    repo = DuckDBRepository(db_dir / "test_analytics.duckdb")
    counts = repo.ingest_directory(RAW_DATA_DIR)
    assert counts["transactions"] == 15_200
    assert counts["monthly_summary"] == 4
    assert counts["channel_breakdown"] == 16
    return repo


def test_list_tables_and_schema_grounding(seeded_repo: DuckDBRepository) -> None:
    """Schema grounding captures exact row counts, date bounds, and enum values."""
    tables = seeded_repo.list_tables()
    assert tables == ["channel_breakdown", "monthly_summary", "transactions"]

    summaries = {s.table_name: s for s in seeded_repo.get_schema_grounding()}
    tx = summaries["transactions"]
    assert tx.row_count == 15_200
    assert tx.date_bounds["tx_date"] == {"min": "2026-08-01", "max": "2026-11-30"}
    assert set(tx.enum_values["channel"]) == {
        "Credit Card",
        "E-Wallet",
        "QRIS",
        "Virtual Account",
    }
    assert set(tx.enum_values["status"]) == {"FAILED", "PENDING", "REFUNDED", "SUCCESS"}
    assert "GW_TIMEOUT_504" in tx.enum_values["error_code"]

    prompt_block = seeded_repo.format_schema_for_prompt()
    assert "Table `transactions` (15,200 rows)" in prompt_block
    assert "GW_TIMEOUT_504" in prompt_block


@pytest.mark.parametrize(
    "forbidden_sql",
    [
        "DROP TABLE transactions",
        "DELETE FROM transactions WHERE status = 'FAILED'",
        "UPDATE transactions SET status = 'SUCCESS'",
        "INSERT INTO transactions (transaction_id) VALUES ('X')",
        "ALTER TABLE transactions ADD COLUMN evil VARCHAR",
        "COPY transactions TO 'leak.csv'",
        "PRAGMA version",
        "SELECT 1; DROP TABLE transactions;",
        "-- harmless comment\nDELETE FROM transactions",
        "/* block comment */ DROP TABLE transactions",
        "   ",
    ],
)
def test_guardrail_rejects_mutating_and_unsafe_sql(
    seeded_repo: DuckDBRepository,
    forbidden_sql: str,
) -> None:
    """Every non-SELECT/WITH, mutating, or multi-statement query is deterministically rejected."""
    with pytest.raises(SQLGuardrailError):
        validate_read_only_sql(forbidden_sql)

    res = seeded_repo.execute_read_only_sql(forbidden_sql)
    assert res.ok is False
    assert res.error is not None
    assert res.hint is not None
    assert res.rows == []


def test_guardrail_allows_keywords_inside_string_literals(seeded_repo: DuckDBRepository) -> None:
    """Forbidden keywords inside quoted string values do not trigger false rejections."""
    res = seeded_repo.execute_read_only_sql(
        "SELECT COUNT(*) AS cnt FROM transactions WHERE channel = 'DROP DELETE UPDATE'"
    )
    assert res.ok is True
    assert res.rows == [{"cnt": 0}]


def test_row_limit_enforced_at_50_rows(seeded_repo: DuckDBRepository) -> None:
    """Queries returning >50 rows are automatically capped at 50 with truncated=True."""
    res = seeded_repo.execute_read_only_sql("SELECT transaction_id, tx_date FROM transactions")
    assert res.ok is True
    assert res.row_count == MAX_RETURNED_ROWS
    assert len(res.rows) == 50
    assert res.truncated is True

    # Even if caller requests max_rows > 50, hard cap remains 50
    res_override = seeded_repo.execute_read_only_sql(
        "SELECT transaction_id FROM transactions LIMIT 200",
        max_rows=500,
    )
    assert res_override.row_count == 50
    assert res_override.truncated is True


def test_duckdb_syntax_error_returns_actionable_hint(seeded_repo: DuckDBRepository) -> None:
    """Invalid column names return structured error + table hint for agent self-correction."""
    res = seeded_repo.execute_read_only_sql("SELECT nonexistent_col FROM transactions")
    assert res.ok is False
    assert res.error is not None and "nonexistent_col" in res.error
    assert res.hint is not None and "transactions" in res.hint
