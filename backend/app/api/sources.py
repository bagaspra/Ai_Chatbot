"""Knowledge source inspection and safe file upload endpoints (/api/sources)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile

from backend.app.api.deps import AppContainer, get_container
from backend.app.api.schemas import (
    DocumentSourceItem,
    SourcesListResponse,
    TableColumnItem,
    TableSourceItem,
    UploadSourceResponse,
)
from backend.app.data.duckdb_repo import sanitize_identifier
from backend.app.data.qdrant_repo import SUPPORTED_DOC_EXTENSIONS, DocumentIngestionError

router = APIRouter(prefix="/api", tags=["sources"])
ContainerDep = Annotated[AppContainer, Depends(get_container)]

STRUCTURED_EXTENSIONS = {".csv", ".xlsx"}
ALLOWED_UPLOAD_EXTENSIONS = STRUCTURED_EXTENSIONS | SUPPORTED_DOC_EXTENSIONS
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


def _sanitize_upload_filename(raw_name: str | None) -> tuple[str, str]:
    """Validate and sanitize an uploaded filename, returning `(safe_name, lower_suffix)`."""
    if not raw_name or not raw_name.strip():
        raise HTTPException(status_code=400, detail="Nama file upload tidak boleh kosong.")

    if ".." in raw_name or "/" in raw_name or "\\" in raw_name:
        raise HTTPException(status_code=400, detail="Nama file mengandung karakter path tidak valid.")

    base_name = Path(raw_name).name
    suffix = Path(base_name).suffix.lower()
    if suffix not in ALLOWED_UPLOAD_EXTENSIONS:
        allowed = ", ".join(sorted(ALLOWED_UPLOAD_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=f"Format file '{suffix or '(tanpa ekstensi)'}' tidak didukung. Gunakan: {allowed}.",
        )

    cleaned_stem = _SAFE_FILENAME_RE.sub("_", Path(base_name).stem).strip("._-") or "uploaded_file"
    return f"{cleaned_stem}{suffix}", suffix


@router.get("/sources", response_model=SourcesListResponse)
def list_sources(container: ContainerDep) -> SourcesListResponse:
    """List structured DuckDB tables (with schema & sample rows) and indexed Qdrant documents."""
    duck_repo, qdrant_repo = container.get_repositories()

    tables: list[TableSourceItem] = []
    if duck_repo.db_path.exists():
        for summary in duck_repo.get_schema_grounding():
            sample_rows = duck_repo.get_sample_rows(summary.table_name, limit=5)
            tables.append(
                TableSourceItem(
                    table_name=summary.table_name,
                    row_count=summary.row_count,
                    columns=[
                        TableColumnItem(name=col.name, data_type=col.data_type)
                        for col in summary.columns
                    ],
                    date_bounds=summary.date_bounds,
                    enum_values=summary.enum_values,
                    sample_rows=sample_rows,
                )
            )

    documents = [
        DocumentSourceItem.model_validate(item) for item in qdrant_repo.list_sources()
    ]
    return SourcesListResponse(tables=tables, documents=documents)


@router.post("/sources/upload", response_model=UploadSourceResponse)
async def upload_source(
    container: ContainerDep,
    file: Annotated[UploadFile, File(...)],
) -> UploadSourceResponse:
    """Validate and ingest an uploaded CSV/XLSX table or PDF/DOCX/TXT/MD operational document."""
    safe_name, suffix = _sanitize_upload_filename(file.filename)

    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File upload kosong (0 byte).")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Ukuran file melebihi batas maksimum {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.",
        )

    uploads_dir = Path(container.settings.data_dir) / "uploads"
    uploads_dir.mkdir(parents=True, exist_ok=True)
    saved_path = uploads_dir / safe_name
    saved_path.write_bytes(content)

    duck_repo, qdrant_repo = container.get_repositories()

    try:
        if suffix in STRUCTURED_EXTENSIONS:
            if suffix == ".csv":
                row_count = duck_repo.ingest_csv(saved_path)
                table_name = sanitize_identifier(saved_path.stem)
                ingested_tables = {table_name: row_count}
            else:
                ingested_tables = duck_repo.ingest_xlsx(saved_path)
            container.refresh_agent_if_ready()
            return UploadSourceResponse(
                source_type="structured",
                filename=safe_name,
                ingested_tables=ingested_tables,
            )

        chunk_count = qdrant_repo.ingest_file(saved_path)
        container.refresh_agent_if_ready()
        return UploadSourceResponse(
            source_type="document",
            filename=safe_name,
            chunk_count=chunk_count,
        )
    except (DocumentIngestionError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=422, detail=f"Gagal memproses file '{safe_name}': {exc}"
        ) from exc
