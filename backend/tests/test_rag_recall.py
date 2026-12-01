"""Layer 3 retrieval recall tests (Categories D & E) for Qdrant Hybrid RAG (F04)."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.app.data.qdrant_repo import QdrantHybridRepository

DOCS_DIR = Path("data/raw/docs")


@pytest.fixture(scope="module")
def indexed_repo() -> QdrantHybridRepository:
    """Build an in-memory Qdrant hybrid index over the seeded operational documents once."""
    repo = QdrantHybridRepository(storage_path=None)
    repo.ingest_directory(DOCS_DIR)
    yield repo
    repo.close()


def test_category_d_sop_timeout_handling_top3(indexed_repo: QdrantHybridRepository) -> None:
    """SOP procedure for GW_TIMEOUT_504 must rank in Top 3 with accurate section metadata."""
    hits = indexed_repo.search(
        "Bagaimana prosedur penanganan transaksi gagal akibat GW_TIMEOUT_504 dan kapan eskalasi P1?",
        top_k=3,
        mode="hybrid",
    )
    assert len(hits) == 3
    assert any(
        h.source_file == "SOP_Penanganan_Transaksi_Gagal.pdf"
        and "Auto-Reversal" in h.text
        and "8%" in h.text
        for h in hits
    ), f"Expected SOP Section 3.2 in top 3, got: {[(h.source_file, h.section_title) for h in hits]}"


def test_category_d_auto_reversal_vs_manual_refund_top3(
    indexed_repo: QdrantHybridRepository,
) -> None:
    """Comparison between Auto-Reversal and Manual Refund must retrieve SOP Section 4 in Top 3."""
    hits = indexed_repo.search(
        "Apa perbedaan prosedur Auto-Reversal dan Manual Refund untuk transaksi gagal?",
        top_k=3,
        mode="hybrid",
    )
    assert len(hits) == 3
    assert any(
        h.source_file == "SOP_Penanganan_Transaksi_Gagal.pdf"
        and "Auto-Reversal" in h.text
        and "Manual Refund" in h.text
        and "3x24 jam" in h.text
        for h in hits
    ), f"Expected SOP Section 4 in top 3, got: {[(h.source_file, h.section_title) for h in hits]}"


def test_category_d_error_dictionary_and_channel_sla_top3(
    indexed_repo: QdrantHybridRepository,
) -> None:
    """Technical error dictionary and SLA target query must retrieve DOCX in Top 3."""
    hits = indexed_repo.search(
        "Berapa target SLA keberhasilan dan latensi kanal Virtual Account dan QRIS?",
        top_k=3,
        mode="hybrid",
    )
    assert len(hits) == 3
    assert any(
        h.source_file == "Kamus_Kode_Error_dan_SLA_Kanal.docx"
        and "Virtual Account" in h.text
        and "95,0%" in h.text
        for h in hits
    ), f"Expected SLA section in top 3, got: {[(h.source_file, h.section_title) for h in hits]}"


def test_category_e_incident_root_cause_top3(indexed_repo: QdrantHybridRepository) -> None:
    """Cross-source root-cause query for Nov 2026 BANK_BCA_VA spike must retrieve incident report."""
    hits = indexed_repo.search(
        "Mengapa tingkat kegagalan Virtual Account BANK_BCA_VA melonjak di bulan November 2026?",
        top_k=3,
        mode="hybrid",
    )
    assert len(hits) == 3
    assert any(
        h.source_file == "Laporan_Insiden_Operasional_Gateway.txt"
        and "BANK_BCA_VA" in h.text
        and ("GW-REL-2026.11.12" in h.text or "max_pool_connections" in h.text)
        for h in hits
    ), f"Expected Incident Report in top 3, got: {[(h.source_file, h.section_title) for h in hits]}"


def test_hybrid_exact_code_recall_top3(indexed_repo: QdrantHybridRepository) -> None:
    """Exact release/hotfix identifiers must be retrieved cleanly via BM25 + Dense RRF."""
    hits = indexed_repo.search("hotfix GW-HF-2026.11.27 BANK_BCA_VA", top_k=3, mode="hybrid")
    assert len(hits) >= 1
    assert hits[0].source_file == "Laporan_Insiden_Operasional_Gateway.txt"
    assert "GW-HF-2026.11.27" in hits[0].text
