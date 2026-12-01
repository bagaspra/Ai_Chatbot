"""Layer 2 tests (F06): /api/sources inspection and safe file upload validation."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.app.api.sources import MAX_UPLOAD_BYTES
from backend.app.core.config import Settings
from backend.app.data.duckdb_repo import DuckDBRepository
from backend.app.data.qdrant_repo import QdrantHybridRepository
from backend.app.main import create_app

RAW_CSV = Path("data/raw/transactions.csv")
DOCS_DIR = Path("data/raw/docs")


def _make_isolated_client(tmp_path: Path):
    duck_repo = DuckDBRepository(tmp_path / "analytics.duckdb")
    duck_repo.ingest_csv(RAW_CSV, table_name="transactions")

    qdrant_repo = QdrantHybridRepository(storage_path=None)
    qdrant_repo.ingest_directory(DOCS_DIR)

    settings = Settings(DEEPSEEK_API_KEY="", DATA_DIR=tmp_path)
    app = create_app(settings=settings, duck_repo=duck_repo, qdrant_repo=qdrant_repo)
    return app, duck_repo, qdrant_repo


def test_list_sources_returns_tables_and_indexed_documents(tmp_path: Path) -> None:
    app, _, qdrant_repo = _make_isolated_client(tmp_path)
    try:
        with TestClient(app) as client:
            resp = client.get("/api/sources")
            assert resp.status_code == 200
            payload = resp.json()

            assert len(payload["tables"]) == 1
            tx_table = payload["tables"][0]
            assert tx_table["table_name"] == "transactions"
            assert tx_table["row_count"] == 15_200
            assert len(tx_table["columns"]) >= 8
            assert len(tx_table["sample_rows"]) == 5

            doc_names = {d["source_file"] for d in payload["documents"]}
            assert doc_names == {
                "SOP_Penanganan_Transaksi_Gagal.pdf",
                "Kamus_Kode_Error_dan_SLA_Kanal.docx",
                "Laporan_Insiden_Operasional_Gateway.txt",
            }
    finally:
        qdrant_repo.close()


def test_upload_csv_and_txt_ingests_into_repositories(tmp_path: Path) -> None:
    app, _, qdrant_repo = _make_isolated_client(tmp_path)
    try:
        with TestClient(app) as client:
            csv_bytes = b"merchant_id,region,sla_tier\nM001,Jakarta,Gold\nM002,Surabaya,Silver\n"
            csv_resp = client.post(
                "/api/sources/upload",
                files={"file": ("merchants_extra.csv", csv_bytes, "text/csv")},
            )
            assert csv_resp.status_code == 200
            csv_body = csv_resp.json()
            assert csv_body["source_type"] == "structured"
            assert csv_body["ingested_tables"] == {"merchants_extra": 2}

            txt_bytes = (
                b"# Memo Eskalasi Baru\n\n"
                b"## 1. Prosedur Merchant VIP\n"
                b"Merchant tier Gold wajib mendapat eskalasi dalam 10 menit bila error GW_TIMEOUT_504.\n"
            )
            txt_resp = client.post(
                "/api/sources/upload",
                files={"file": ("memo_vip.txt", txt_bytes, "text/plain")},
            )
            assert txt_resp.status_code == 200
            txt_body = txt_resp.json()
            assert txt_body["source_type"] == "document"
            assert txt_body["chunk_count"] >= 1

            # Both newly uploaded sources must appear in GET /api/sources
            sources = client.get("/api/sources").json()
            assert any(t["table_name"] == "merchants_extra" for t in sources["tables"])
            assert any(d["source_file"] == "memo_vip.txt" for d in sources["documents"])
    finally:
        qdrant_repo.close()


def test_upload_rejects_unsafe_types_traversal_empty_and_oversized(tmp_path: Path) -> None:
    app, _, qdrant_repo = _make_isolated_client(tmp_path)
    try:
        with TestClient(app) as client:
            bad_ext = client.post(
                "/api/sources/upload",
                files={"file": ("shell.py", b"print('hi')", "text/x-python")},
            )
            assert bad_ext.status_code == 400

            traversal = client.post(
                "/api/sources/upload",
                files={"file": ("../escape.txt", b"hello", "text/plain")},
            )
            assert traversal.status_code == 400

            empty = client.post(
                "/api/sources/upload",
                files={"file": ("empty.txt", b"", "text/plain")},
            )
            assert empty.status_code == 400

            too_large = client.post(
                "/api/sources/upload",
                files={"file": ("huge.txt", b"a" * (MAX_UPLOAD_BYTES + 10), "text/plain")},
            )
            assert too_large.status_code == 413
    finally:
        qdrant_repo.close()
