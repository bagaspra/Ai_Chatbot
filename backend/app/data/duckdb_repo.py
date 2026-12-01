"""Embedded DuckDB OLAP repository with strict read-only SQL guardrails.

Architectural boundary (ARCH-001):
  This module MUST remain framework-agnostic (zero FastAPI or LangGraph imports).
"""

from __future__ import annotations

import datetime as dt
import decimal
import re
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import duckdb
from openpyxl import load_workbook

MAX_RETURNED_ROWS = 50
MAX_ENUM_CARDINALITY = 15

_IDENTIFIER_RE = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")
_FORBIDDEN_SQL_KEYWORDS = frozenset(
    {
        "DROP",
        "DELETE",
        "UPDATE",
        "INSERT",
        "ALTER",
        "CREATE",
        "REPLACE",
        "TRUNCATE",
        "COPY",
        "ATTACH",
        "DETACH",
        "INSTALL",
        "LOAD",
        "EXPORT",
        "IMPORT",
        "PRAGMA",
        "CALL",
        "EXECUTE",
        "MERGE",
        "GRANT",
        "REVOKE",
        "VACUUM",
    }
)


class SQLGuardrailError(ValueError):
    """Raised when an analytical SQL query violates read-only safety constraints."""


@dataclass(frozen=True)
class ColumnMeta:
    """Metadata for a single DuckDB table column."""

    name: str
    data_type: str


@dataclass(frozen=True)
class TableSchemaSummary:
    """Compact schema grounding summary for a DuckDB table."""

    table_name: str
    row_count: int
    columns: list[ColumnMeta]
    date_bounds: dict[str, dict[str, str]] = field(default_factory=dict)
    enum_values: dict[str, list[str]] = field(default_factory=dict)


@dataclass(frozen=True)
class SQLQueryResult:
    """Structured result from read-only analytical SQL execution."""

    sql: str
    columns: list[str]
    rows: list[dict[str, Any]]
    row_count: int
    truncated: bool
    execution_ms: float
    error: str | None = None
    hint: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


def sanitize_identifier(raw_name: str) -> str:
    """Convert an arbitrary file or sheet name into a safe SQL identifier."""
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", raw_name.strip().lower()).strip("_")
    if not cleaned:
        cleaned = "table_data"
    if cleaned[0].isdigit():
        cleaned = f"t_{cleaned}"
    if not _IDENTIFIER_RE.match(cleaned):
        raise ValueError(f"Invalid SQL identifier derived from '{raw_name}'.")
    return cleaned


def _strip_comments_and_strings(sql: str) -> str:
    """Remove SQL comments and single-quoted string literals for safe keyword inspection."""
    result: list[str] = []
    i = 0
    n = len(sql)
    while i < n:
        ch = sql[i]
        # Single-line comment -- ...
        if ch == "-" and i + 1 < n and sql[i + 1] == "-":
            i += 2
            while i < n and sql[i] != "\n":
                i += 1
            result.append(" ")
            continue
        # Block comment /* ... */
        if ch == "/" and i + 1 < n and sql[i + 1] == "*":
            i += 2
            while i + 1 < n and not (sql[i] == "*" and sql[i + 1] == "/"):
                i += 1
            i += 2
            result.append(" ")
            continue
        # Single-quoted string literal (handles escaped '')
        if ch == "'":
            i += 1
            while i < n:
                if sql[i] == "'":
                    if i + 1 < n and sql[i + 1] == "'":
                        i += 2
                        continue
                    i += 1
                    break
                i += 1
            result.append(" '' ")
            continue
        result.append(ch)
        i += 1
    return "".join(result)


def validate_read_only_sql(sql_query: str) -> str:
    """Validate that a SQL query is a single read-only SELECT or WITH statement.

    Returns the cleaned SQL without trailing semicolon, or raises SQLGuardrailError.
    """
    if not isinstance(sql_query, str) or not sql_query.strip():
        raise SQLGuardrailError("SQL query must be a non-empty string.")

    cleaned = sql_query.strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    sanitized = _strip_comments_and_strings(cleaned)
    if ";" in sanitized:
        raise SQLGuardrailError(
            "Multiple SQL statements separated by ';' are forbidden. Submit one SELECT/WITH query."
        )

    tokens = re.findall(r"[A-Za-z_][A-Za-z0-9_]*", sanitized)
    if not tokens:
        raise SQLGuardrailError("SQL query contains no executable tokens.")

    first_keyword = tokens[0].upper()
    if first_keyword not in {"SELECT", "WITH"}:
        raise SQLGuardrailError(
            f"Only read-only SELECT or WITH queries are allowed (got '{first_keyword}')."
        )

    upper_tokens = {tok.upper() for tok in tokens}
    forbidden_found = sorted(upper_tokens.intersection(_FORBIDDEN_SQL_KEYWORDS))
    if forbidden_found:
        raise SQLGuardrailError(
            f"Forbidden non-read-only SQL keyword(s) detected: {', '.join(forbidden_found)}."
        )

    return cleaned


def _serialize_value(value: Any) -> Any:
    """Convert DuckDB Python values into JSON-safe primitives."""
    if value is None or isinstance(value, bool | int | float | str):
        return value
    if isinstance(value, dt.datetime | dt.date):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return float(value)
    return str(value)


class DuckDBRepository:
    """Repository managing embedded DuckDB ingestion, schema grounding, and read-only SQL."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)

    def _connect_rw(self) -> duckdb.DuckDBPyConnection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        return duckdb.connect(str(self.db_path), read_only=False)

    def _connect_ro(self) -> duckdb.DuckDBPyConnection:
        if not self.db_path.exists():
            raise FileNotFoundError(
                f"DuckDB database not found at '{self.db_path}'. Ingest data first."
            )
        return duckdb.connect(str(self.db_path), read_only=True)

    def ingest_csv(self, csv_path: Path, table_name: str | None = None) -> int:
        """Ingest a UTF-8 CSV file into DuckDB, returning inserted row count."""
        source = Path(csv_path)
        if not source.is_file():
            raise FileNotFoundError(f"CSV file not found: {source}")

        target_table = sanitize_identifier(table_name or source.stem)
        posix_src = source.resolve().as_posix()

        with self._connect_rw() as con:
            if target_table == "transactions":
                con.execute(
                    f"""
                    CREATE OR REPLACE TABLE {target_table} AS
                    SELECT
                        CAST(transaction_id AS VARCHAR) AS transaction_id,
                        CAST(created_at AS TIMESTAMP) AS created_at,
                        CAST(tx_date AS DATE) AS tx_date,
                        CAST(channel AS VARCHAR) AS channel,
                        CAST(category AS VARCHAR) AS category,
                        CAST(provider AS VARCHAR) AS provider,
                        CAST(amount_idr AS BIGINT) AS amount_idr,
                        CAST(status AS VARCHAR) AS status,
                        NULLIF(TRIM(CAST(error_code AS VARCHAR)), '') AS error_code,
                        CAST(latency_ms AS INTEGER) AS latency_ms
                    FROM read_csv_auto(?, header=true, nullstr='')
                    """,
                    [posix_src],
                )
            else:
                con.execute(
                    f"""
                    CREATE OR REPLACE TABLE {target_table} AS
                    SELECT * FROM read_csv_auto(?, header=true)
                    """,
                    [posix_src],
                )
            row_count = con.execute(f"SELECT COUNT(*) FROM {target_table}").fetchone()
            return int(row_count[0]) if row_count else 0

    def ingest_xlsx(self, xlsx_path: Path, table_prefix: str | None = None) -> dict[str, int]:
        """Ingest all non-empty worksheets from an Excel .xlsx workbook into DuckDB."""
        source = Path(xlsx_path)
        if not source.is_file():
            raise FileNotFoundError(f"Excel file not found: {source}")

        wb = load_workbook(source, read_only=True, data_only=True)
        loaded: dict[str, int] = {}
        try:
            with self._connect_rw() as con:
                for sheet_name in wb.sheetnames:
                    ws = wb[sheet_name]
                    rows_iter = ws.iter_rows(values_only=True)
                    header = next(rows_iter, None)
                    if not header or not any(cell is not None for cell in header):
                        continue

                    cols = [
                        sanitize_identifier(str(col) if col is not None else f"col_{idx}")
                        for idx, col in enumerate(header)
                    ]
                    data_rows = [
                        tuple(row[: len(cols)])
                        for row in rows_iter
                        if any(cell is not None for cell in row)
                    ]
                    if not data_rows:
                        continue

                    raw_table = f"{table_prefix}_{sheet_name}" if table_prefix else sheet_name
                    target_table = sanitize_identifier(raw_table)

                    col_defs = []
                    for col_idx, col_name in enumerate(cols):
                        sample_vals = [r[col_idx] for r in data_rows if r[col_idx] is not None]
                        if sample_vals and all(
                            isinstance(v, int) and not isinstance(v, bool) for v in sample_vals
                        ):
                            sql_type = "BIGINT"
                        elif sample_vals and all(
                            isinstance(v, int | float) and not isinstance(v, bool)
                            for v in sample_vals
                        ):
                            sql_type = "DOUBLE"
                        else:
                            sql_type = "VARCHAR"
                        col_defs.append(f"{col_name} {sql_type}")

                    con.execute(f"DROP TABLE IF EXISTS {target_table}")
                    con.execute(f"CREATE TABLE {target_table} ({', '.join(col_defs)})")
                    placeholders = ", ".join("?" for _ in cols)
                    con.executemany(
                        f"INSERT INTO {target_table} VALUES ({placeholders})",
                        data_rows,
                    )
                    loaded[target_table] = len(data_rows)
        finally:
            wb.close()

        return loaded

    def ingest_directory(self, raw_dir: Path) -> dict[str, int]:
        """Ingest all CSV and XLSX files directly inside a raw data directory."""
        base = Path(raw_dir)
        counts: dict[str, int] = {}
        for csv_file in sorted(base.glob("*.csv")):
            table_name = sanitize_identifier(csv_file.stem)
            counts[table_name] = self.ingest_csv(csv_file, table_name=table_name)
        for xlsx_file in sorted(base.glob("*.xlsx")):
            counts.update(self.ingest_xlsx(xlsx_file))
        return counts

    def list_tables(self) -> list[str]:
        """Return sorted list of user tables in DuckDB (read-only)."""
        with self._connect_ro() as con:
            rows = con.execute(
                """
                SELECT table_name
                FROM information_schema.tables
                WHERE table_schema = 'main' AND table_type = 'BASE TABLE'
                ORDER BY table_name
                """
            ).fetchall()
            return [str(r[0]) for r in rows]

    def get_sample_rows(self, table_name: str, limit: int = 5) -> list[dict[str, Any]]:
        """Return up to `limit` sample rows from a validated table (read-only)."""
        safe_table = sanitize_identifier(table_name)
        bounded_limit = max(1, min(limit, MAX_RETURNED_ROWS))
        res = self.execute_read_only_sql(
            f"SELECT * FROM {safe_table} LIMIT {bounded_limit}",
            max_rows=bounded_limit,
        )
        return res.rows

    def get_schema_grounding(self) -> list[TableSchemaSummary]:
        """Build compact schema grounding metadata (columns, date bounds, enum values)."""
        summaries: list[TableSchemaSummary] = []
        with self._connect_ro() as con:
            tables = [
                str(r[0])
                for r in con.execute(
                    """
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'main' AND table_type = 'BASE TABLE'
                    ORDER BY table_name
                    """
                ).fetchall()
            ]
            for table in tables:
                row_count = int(con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
                col_rows = con.execute(
                    """
                    SELECT column_name, data_type
                    FROM information_schema.columns
                    WHERE table_schema = 'main' AND table_name = ?
                    ORDER BY ordinal_position
                    """,
                    [table],
                ).fetchall()
                columns = [ColumnMeta(name=str(c[0]), data_type=str(c[1])) for c in col_rows]
                date_bounds: dict[str, dict[str, str]] = {}
                enum_values: dict[str, list[str]] = {}

                for col in columns:
                    dtype_upper = col.data_type.upper()
                    if "DATE" in dtype_upper or "TIMESTAMP" in dtype_upper:
                        min_v, max_v = con.execute(
                            f"SELECT MIN({col.name}), MAX({col.name}) FROM {table}"
                        ).fetchone()
                        if min_v is not None and max_v is not None:
                            date_bounds[col.name] = {
                                "min": str(_serialize_value(min_v)),
                                "max": str(_serialize_value(max_v)),
                            }
                    elif dtype_upper == "VARCHAR" and not col.name.endswith("_id"):
                        distinct_cnt = int(
                            con.execute(
                                f"SELECT COUNT(DISTINCT {col.name}) FROM {table} "
                                f"WHERE {col.name} IS NOT NULL"
                            ).fetchone()[0]
                        )
                        if 0 < distinct_cnt <= MAX_ENUM_CARDINALITY:
                            vals = con.execute(
                                f"SELECT DISTINCT {col.name} FROM {table} "
                                f"WHERE {col.name} IS NOT NULL ORDER BY {col.name}"
                            ).fetchall()
                            enum_values[col.name] = [str(v[0]) for v in vals]

                summaries.append(
                    TableSchemaSummary(
                        table_name=table,
                        row_count=row_count,
                        columns=columns,
                        date_bounds=date_bounds,
                        enum_values=enum_values,
                    )
                )
        return summaries

    def format_schema_for_prompt(self) -> str:
        """Render a concise schema grounding block suitable for an LLM system prompt."""
        summaries = self.get_schema_grounding()
        if not summaries:
            return "No tables available in DuckDB."

        lines: list[str] = ["Available DuckDB Tables (Read-Only):"]
        for tbl in summaries:
            col_list = ", ".join(f"{c.name} ({c.data_type})" for c in tbl.columns)
            lines.append(f"- Table `{tbl.table_name}` ({tbl.row_count:,} rows): {col_list}")
            for col_name, bounds in tbl.date_bounds.items():
                lines.append(f"  - Date range `{col_name}`: {bounds['min']} to {bounds['max']}")
            for col_name, values in tbl.enum_values.items():
                lines.append(f"  - Values `{col_name}`: {', '.join(values)}")
        return "\n".join(lines)

    def execute_read_only_sql(
        self,
        sql_query: str,
        max_rows: int = MAX_RETURNED_ROWS,
    ) -> SQLQueryResult:
        """Execute a validated read-only SELECT/WITH query capped at `max_rows` (<=50)."""
        started = time.perf_counter()
        bounded_max = max(1, min(max_rows, MAX_RETURNED_ROWS))

        try:
            cleaned_sql = validate_read_only_sql(sql_query)
        except SQLGuardrailError as exc:
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            return SQLQueryResult(
                sql=sql_query,
                columns=[],
                rows=[],
                row_count=0,
                truncated=False,
                execution_ms=elapsed,
                error=str(exc),
                hint="Rewrite as a single read-only SELECT or WITH query without DDL/DML.",
            )

        wrapped_sql = f"SELECT * FROM ({cleaned_sql}) AS _agent_query LIMIT {bounded_max + 1}"
        try:
            with self._connect_ro() as con:
                cursor = con.execute(wrapped_sql)
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                fetched = cursor.fetchall()
        except duckdb.Error as exc:
            elapsed = round((time.perf_counter() - started) * 1000, 2)
            available_tables = self.list_tables() if self.db_path.exists() else []
            return SQLQueryResult(
                sql=cleaned_sql,
                columns=[],
                rows=[],
                row_count=0,
                truncated=False,
                execution_ms=elapsed,
                error=f"DuckDB execution error: {exc}",
                hint=(
                    f"Verify column names and DuckDB SQL syntax. "
                    f"Available tables: {', '.join(available_tables) or 'none'}."
                ),
            )

        truncated = len(fetched) > bounded_max
        capped = fetched[:bounded_max]
        rows = [
            {col: _serialize_value(val) for col, val in zip(columns, raw_row, strict=True)}
            for raw_row in capped
        ]
        elapsed = round((time.perf_counter() - started) * 1000, 2)

        return SQLQueryResult(
            sql=cleaned_sql,
            columns=columns,
            rows=rows,
            row_count=len(rows),
            truncated=truncated,
            execution_ms=elapsed,
        )
