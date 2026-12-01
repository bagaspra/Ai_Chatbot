"""Layer 2 unit tests for Qdrant Local + FastEmbed Hybrid RAG Repository (F04)."""

from __future__ import annotations

from pathlib import Path

import pytest

from backend.app.data.qdrant_repo import (
    DocumentIngestionError,
    QdrantHybridRepository,
    parse_document_chunks,
)

DOCS_DIR = Path("data/raw/docs")


def test_parse_pdf_docx_txt_preserves_headings_and_citations() -> None:
    """Structure-aware parsers should preserve source_file, file_type, section_title, and page/part."""
    pdf_chunks = parse_document_chunks(DOCS_DIR / "SOP_Penanganan_Transaksi_Gagal.pdf")
    assert len(pdf_chunks) >= 5
    assert all(c.source_file == "SOP_Penanganan_Transaksi_Gagal.pdf" for c in pdf_chunks)
    assert all(c.file_type == "pdf" for c in pdf_chunks)
    assert all(c.page_or_part.startswith("Hal. ") for c in pdf_chunks)
    assert any("3.2" in c.section_title and "GW_TIMEOUT_504" in c.text for c in pdf_chunks)

    docx_chunks = parse_document_chunks(DOCS_DIR / "Kamus_Kode_Error_dan_SLA_Kanal.docx")
    assert len(docx_chunks) >= 5
    assert all(c.source_file == "Kamus_Kode_Error_dan_SLA_Kanal.docx" for c in docx_chunks)
    assert all(c.file_type == "docx" for c in docx_chunks)
    assert any("GW_TIMEOUT_504" in c.section_title for c in docx_chunks)
    assert any("SLA" in c.section_title for c in docx_chunks)

    txt_chunks = parse_document_chunks(DOCS_DIR / "Laporan_Insiden_Operasional_Gateway.txt")
    assert len(txt_chunks) >= 4
    assert all(c.source_file == "Laporan_Insiden_Operasional_Gateway.txt" for c in txt_chunks)
    assert all(c.file_type == "txt" for c in txt_chunks)
    assert any("Akar Masalah" in c.section_title for c in txt_chunks)


def test_parse_document_rejects_unsupported_or_missing_file(tmp_path: Path) -> None:
    """Unsupported extensions and missing paths must raise DocumentIngestionError."""
    bad_file = tmp_path / "payload.bin"
    bad_file.write_bytes(b"\x00\x01\x02")
    with pytest.raises(DocumentIngestionError, match="Unsupported document format"):
        parse_document_chunks(bad_file)

    with pytest.raises(DocumentIngestionError, match="not found"):
        parse_document_chunks(tmp_path / "does_not_exist.pdf")


def test_idempotent_ingestion_and_local_persistence(tmp_path: Path) -> None:
    """Re-ingesting the same directory must not duplicate chunks, and disk state must persist."""
    storage_dir = tmp_path / "qdrant_local"
    with QdrantHybridRepository(storage_path=storage_dir) as repo:
        first_counts = repo.ingest_directory(DOCS_DIR)
        assert set(first_counts.keys()) == {
            "SOP_Penanganan_Transaksi_Gagal.pdf",
            "Kamus_Kode_Error_dan_SLA_Kanal.docx",
            "Laporan_Insiden_Operasional_Gateway.txt",
        }
        total_first = repo.count_chunks()
        assert total_first == sum(first_counts.values())
        assert total_first >= 14

        # Second ingest must overwrite deterministically with zero duplicates
        repo.ingest_directory(DOCS_DIR)
        assert repo.count_chunks() == total_first

    # Re-open from disk and confirm persistence + source listing
    with QdrantHybridRepository(storage_path=storage_dir) as reopened:
        assert reopened.count_chunks() == total_first
        sources = reopened.list_sources()
        assert len(sources) == 3
        source_names = [s["source_file"] for s in sources]
        assert "SOP_Penanganan_Transaksi_Gagal.pdf" in source_names
        assert all(s["chunk_count"] > 0 and len(s["sections"]) > 0 for s in sources)


def test_search_modes_and_source_filter_contract() -> None:
    """Hybrid, dense, and sparse modes should return valid citation dicts and honor source filter."""
    with QdrantHybridRepository(storage_path=None) as repo:
        repo.ingest_directory(DOCS_DIR)

        assert repo.search("   ") == []

        for mode in ("hybrid", "dense", "sparse"):
            hits = repo.search("GW_TIMEOUT_504 Auto-Reversal", top_k=3, mode=mode)  # type: ignore[arg-type]
            assert len(hits) >= 1
            first = hits[0].to_dict()
            for key in (
                "doc_id",
                "source_file",
                "file_type",
                "section_title",
                "page_or_part",
                "score",
                "excerpt",
                "text",
            ):
                assert key in first
            assert first["source_file"]
            assert first["section_title"]

        filtered = repo.search(
            "GW_TIMEOUT_504",
            top_k=5,
            mode="hybrid",
            source_file="Laporan_Insiden_Operasional_Gateway.txt",
        )
        assert len(filtered) >= 1
        assert all(
            h.source_file == "Laporan_Insiden_Operasional_Gateway.txt" for h in filtered
        )
