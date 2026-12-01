"""Unit and integrity tests for F02 deterministic dataset and operational document seeding."""

import csv
from collections import Counter
from pathlib import Path

from docx import Document as DocxDocument
from openpyxl import load_workbook
from pypdf import PdfReader

from backend.scripts.seed_data import (
    TRANSACTION_COLUMNS,
    run_seed,
    verify_seed_outputs,
)


def test_seed_is_deterministic_and_matches_schema(tmp_path: Path) -> None:
    """Running seed twice produces identical CSV rows with full 4-month coverage."""
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"

    result_a = run_seed(output_dir=dir_a)
    result_b = run_seed(output_dir=dir_b)

    verify_seed_outputs(result_a)
    assert result_a.total_rows == 15_200
    assert result_a.transactions_csv.read_text(encoding="utf-8") == result_b.transactions_csv.read_text(
        encoding="utf-8"
    )

    with result_a.transactions_csv.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        assert reader.fieldnames == TRANSACTION_COLUMNS
        rows = list(reader)

    assert len(rows) == 15_200
    tx_ids = {r["transaction_id"] for r in rows}
    assert len(tx_ids) == len(rows)

    dates = [r["tx_date"] for r in rows]
    assert min(dates).startswith("2026-08-")
    assert max(dates).startswith("2026-11-")
    assert all(int(r["amount_idr"]) > 0 for r in rows)


def test_planted_anomaly_supports_categories_a_through_e(tmp_path: Path) -> None:
    """Seeded transactions exhibit QRIS top volume and a clear Nov 12-26 BANK_BCA_VA spike."""
    result = run_seed(output_dir=tmp_path)

    with result.transactions_csv.open("r", encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))

    channel_counts = Counter(r["channel"] for r in rows)
    assert channel_counts.most_common(1)[0][0] == "QRIS"

    # Overall Nov failure rate rises sharply compared to Oct
    assert result.nov_failure_rate > result.oct_failure_rate + 3.0
    # Virtual Account is the primary failure spike contributor in November
    assert result.nov_va_failure_rate > 12.0

    incident_va_rows = [
        r
        for r in rows
        if "2026-11-12" <= r["tx_date"] <= "2026-11-26"
        and r["channel"] == "Virtual Account"
        and r["provider"] == "BANK_BCA_VA"
    ]
    incident_failed = [r for r in incident_va_rows if r["status"] == "FAILED"]
    assert len(incident_failed) / len(incident_va_rows) > 0.30

    top_error = Counter(r["error_code"] for r in incident_failed).most_common(1)[0][0]
    assert top_error == "GW_TIMEOUT_504"

    # Post-hotfix recovery (Nov 27-30) returns BANK_BCA_VA failure rate to baseline
    post_hotfix_va = [
        r
        for r in rows
        if "2026-11-27" <= r["tx_date"] <= "2026-11-30"
        and r["channel"] == "Virtual Account"
        and r["provider"] == "BANK_BCA_VA"
    ]
    post_fail_rate = sum(1 for r in post_hotfix_va if r["status"] == "FAILED") / len(post_hotfix_va)
    assert post_fail_rate < 0.12


def test_xlsx_and_multiformat_documents_are_readable(tmp_path: Path) -> None:
    """Generated XLSX workbook and PDF/DOCX/TXT operational documents parse cleanly."""
    result = run_seed(output_dir=tmp_path)

    wb = load_workbook(result.summary_xlsx, read_only=True)
    assert wb.sheetnames == ["Monthly_Summary", "Channel_Breakdown"]
    monthly_rows = list(wb["Monthly_Summary"].iter_rows(values_only=True))
    channel_rows = list(wb["Channel_Breakdown"].iter_rows(values_only=True))
    wb.close()
    assert len(monthly_rows) == 5  # header + 4 months
    assert len(channel_rows) == 17  # header + 4 months * 4 channels

    pdf_reader = PdfReader(str(result.sop_pdf))
    pdf_text = "\n".join(page.extract_text() or "" for page in pdf_reader.pages)
    assert "SOP-OPS-014" in pdf_text
    assert "GW_TIMEOUT_504" in pdf_text
    assert "Auto-Reversal" in pdf_text
    assert "Manual Refund" in pdf_text

    docx = DocxDocument(str(result.error_docx))
    docx_text = "\n".join(p.text for p in docx.paragraphs)
    assert "GW_TIMEOUT_504" in docx_text
    assert "ISSUER_DOWN_502" in docx_text
    assert "RATE_LIMIT_429" in docx_text

    txt_text = result.incident_txt.read_text(encoding="utf-8")
    assert "INC-2026-1112" in txt_text
    assert "12 November 2026" in txt_text
    assert "GW-REL-2026.11.12" in txt_text
    assert "BANK_BCA_VA" in txt_text
