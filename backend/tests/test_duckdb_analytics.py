"""Layer 3 analytical SQL benchmark tests covering Question Categories A, B, and C."""

from pathlib import Path

import pytest

from backend.app.data.duckdb_repo import DuckDBRepository

RAW_CSV = Path("data/raw/transactions.csv")


@pytest.fixture(scope="module")
def analytics_repo(tmp_path_factory: pytest.TempPathFactory) -> DuckDBRepository:
    """Build DuckDB instance from seeded transactions.csv for OLAP verification."""
    db_dir = tmp_path_factory.mktemp("duckdb_analytics_tests")
    repo = DuckDBRepository(db_dir / "analytics.duckdb")
    assert repo.ingest_csv(RAW_CSV, table_name="transactions") == 15_200
    return repo


def test_category_a_data_exploration_queries(analytics_repo: DuckDBRepository) -> None:
    """Category A: Monthly totals, status distribution, and top-volume channel."""
    nov_total = analytics_repo.execute_read_only_sql(
        """
        SELECT COUNT(*) AS total_tx, SUM(amount_idr) AS total_idr
        FROM transactions
        WHERE tx_date >= DATE '2026-11-01' AND tx_date < DATE '2026-12-01'
        """
    )
    assert nov_total.ok is True
    assert nov_total.rows[0]["total_tx"] == 4100
    assert nov_total.rows[0]["total_idr"] > 0

    top_channel = analytics_repo.execute_read_only_sql(
        """
        SELECT channel, COUNT(*) AS tx_count
        FROM transactions
        GROUP BY channel
        ORDER BY tx_count DESC
        LIMIT 1
        """
    )
    assert top_channel.ok is True
    assert top_channel.rows[0]["channel"] == "QRIS"


def test_category_b_trend_and_mom_window_comparison(analytics_repo: DuckDBRepository) -> None:
    """Category B: 3-month success rate trend and MoM delta using CTE + LAG()."""
    mom_query = analytics_repo.execute_read_only_sql(
        """
        WITH monthly AS (
            SELECT
                STRFTIME(DATE_TRUNC('month', tx_date), '%Y-%m') AS month,
                COUNT(*) AS total_tx,
                ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'SUCCESS') / COUNT(*), 2) AS success_rate_pct,
                ROUND(100.0 * COUNT(*) FILTER (WHERE status = 'FAILED') / COUNT(*), 2) AS failure_rate_pct
            FROM transactions
            GROUP BY 1
        )
        SELECT
            month,
            total_tx,
            success_rate_pct,
            failure_rate_pct,
            ROUND(failure_rate_pct - LAG(failure_rate_pct) OVER (ORDER BY month), 2) AS mom_fail_delta_pp
        FROM monthly
        ORDER BY month
        """
    )
    assert mom_query.ok is True
    assert len(mom_query.rows) == 4

    by_month = {r["month"]: r for r in mom_query.rows}
    assert by_month["2026-11"]["failure_rate_pct"] > by_month["2026-10"]["failure_rate_pct"] + 3.0
    assert by_month["2026-11"]["mom_fail_delta_pp"] > 3.0
    assert by_month["2026-11"]["success_rate_pct"] < by_month["2026-10"]["success_rate_pct"]


def test_category_c_root_cause_anomaly_drilldown(analytics_repo: DuckDBRepository) -> None:
    """Category C: Isolates Virtual Account -> BANK_BCA_VA -> GW_TIMEOUT_504 starting Nov 12."""
    breakdown = analytics_repo.execute_read_only_sql(
        """
        SELECT
            channel,
            provider,
            error_code,
            COUNT(*) AS failed_tx,
            ROUND(AVG(latency_ms), 1) AS avg_latency_ms
        FROM transactions
        WHERE tx_date >= DATE '2026-11-01' AND status = 'FAILED'
        GROUP BY channel, provider, error_code
        ORDER BY failed_tx DESC
        LIMIT 5
        """
    )
    assert breakdown.ok is True
    top_cause = breakdown.rows[0]
    assert top_cause["channel"] == "Virtual Account"
    assert top_cause["provider"] == "BANK_BCA_VA"
    assert top_cause["error_code"] == "GW_TIMEOUT_504"
    assert top_cause["avg_latency_ms"] > 8000

    onset = analytics_repo.execute_read_only_sql(
        """
        SELECT tx_date, COUNT(*) AS failed_cnt
        FROM transactions
        WHERE channel = 'Virtual Account'
          AND provider = 'BANK_BCA_VA'
          AND status = 'FAILED'
          AND tx_date >= DATE '2026-11-01'
        GROUP BY tx_date
        HAVING COUNT(*) >= 5
        ORDER BY tx_date ASC
        LIMIT 1
        """
    )
    assert onset.ok is True
    assert onset.rows[0]["tx_date"] == "2026-11-12"
