"""Qdrant Local + FastEmbed Hybrid RAG Repository (Dense Multilingual + Sparse BM25 RRF).

Pure data-layer module (zero FastAPI/LangGraph imports per ARCH-001).
Runs 100% locally via FastEmbed ONNX models — never calls DeepSeek /embeddings (ADR-002).
"""

from __future__ import annotations

import re
import uuid
from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from docx import Document as DocxDocument
from fastembed import SparseTextEmbedding, TextEmbedding
from pypdf import PdfReader
from qdrant_client import QdrantClient, models

DEFAULT_COLLECTION_NAME = "operational_docs"
DEFAULT_DENSE_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
DEFAULT_DENSE_DIM = 384
DEFAULT_SPARSE_MODEL = "Qdrant/bm25"

SUPPORTED_DOC_EXTENSIONS = {".pdf", ".docx", ".txt", ".md"}

# Matches numbered section headings such as "1. Tujuan", "3.2 Prosedur Penanganan ..."
_NUMBERED_HEADING_RE = re.compile(r"^\d+(?:\.\d+)*\.?\s+[A-ZÀ-Ý][^\n]{2,120}$")
_MARKDOWN_HEADING_RE = re.compile(r"^(#{1,4})\s+(.+)$")


class DocumentIngestionError(ValueError):
    """Raised when an operational document cannot be parsed or ingested."""


@dataclass(frozen=True)
class DocumentChunk:
    """Structured document chunk preserving source and heading citation metadata."""

    doc_id: str
    source_file: str
    file_type: str
    section_title: str
    page_or_part: str
    text: str
    chunk_index: int

    def to_payload(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "source_file": self.source_file,
            "file_type": self.file_type,
            "section_title": self.section_title,
            "page_or_part": self.page_or_part,
            "text": self.text,
            "chunk_index": self.chunk_index,
        }


@dataclass(frozen=True)
class RetrievedChunk:
    """Ranked retrieval result returned to the agent and citation drawer."""

    doc_id: str
    source_file: str
    file_type: str
    section_title: str
    page_or_part: str
    score: float
    excerpt: str
    text: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "doc_id": self.doc_id,
            "source_file": self.source_file,
            "file_type": self.file_type,
            "section_title": self.section_title,
            "page_or_part": self.page_or_part,
            "score": round(self.score, 4),
            "excerpt": self.excerpt,
            "text": self.text,
        }


@lru_cache(maxsize=2)
def get_dense_embedding_model(model_name: str = DEFAULT_DENSE_MODEL) -> TextEmbedding:
    """Return a cached local FastEmbed multilingual dense embedding model."""
    return TextEmbedding(model_name=model_name)


@lru_cache(maxsize=2)
def get_sparse_embedding_model(model_name: str = DEFAULT_SPARSE_MODEL) -> SparseTextEmbedding:
    """Return a cached local FastEmbed BM25 sparse embedding model."""
    return SparseTextEmbedding(model_name=model_name)


def _normalize_whitespace(text: str) -> str:
    """Collapse noisy spaces while preserving clean paragraph readability."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _split_long_text(text: str, max_chars: int = 900, overlap_chars: int = 120) -> list[str]:
    """Split oversized section text along sentence/newline boundaries with overlap."""
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return [cleaned] if cleaned else []

    chunks: list[str] = []
    start = 0
    text_len = len(cleaned)
    while start < text_len:
        end = min(start + max_chars, text_len)
        if end < text_len:
            # Prefer breaking at newline, period, or space
            split_at = max(
                cleaned.rfind("\n", start + max_chars // 2, end),
                cleaned.rfind(". ", start + max_chars // 2, end),
                cleaned.rfind(" ", start + max_chars // 2, end),
            )
            if split_at > start:
                end = split_at + (1 if cleaned[split_at] == "." else 0)
        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= text_len:
            break
        start = max(end - overlap_chars, start + 1)
    return chunks


def _build_chunks_from_sections(
    source_file: str,
    file_type: str,
    sections: list[tuple[str, str, str]],
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[DocumentChunk]:
    """Convert `(section_title, page_or_part, body)` tuples into `DocumentChunk`s."""
    chunks: list[DocumentChunk] = []
    chunk_idx = 0
    for section_title, page_or_part, body in sections:
        clean_title = section_title.strip() or "Ringkasan Dokumen"
        clean_body = _normalize_whitespace(body)
        if not clean_body:
            continue
        for piece in _split_long_text(clean_body, max_chars=max_chars, overlap_chars=overlap_chars):
            full_text = f"{clean_title}\n{piece}" if clean_title not in piece else piece
            doc_id = f"{source_file}::chunk-{chunk_idx}"
            chunks.append(
                DocumentChunk(
                    doc_id=doc_id,
                    source_file=source_file,
                    file_type=file_type,
                    section_title=clean_title,
                    page_or_part=page_or_part,
                    text=full_text,
                    chunk_index=chunk_idx,
                )
            )
            chunk_idx += 1
    return chunks


def _is_pdf_heading(line: str) -> bool:
    """Detect numbered or uppercase section headings in extracted PDF lines."""
    stripped = line.strip()
    if not stripped or len(stripped) > 130:
        return False
    if _NUMBERED_HEADING_RE.match(stripped):
        return True
    if stripped.isupper() and len(stripped) >= 8 and not stripped.endswith("."):
        return True
    return False


def parse_pdf_chunks(
    file_path: Path,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[DocumentChunk]:
    """Parse a PDF into heading-aware chunks preserving page numbers."""
    reader = PdfReader(str(file_path))
    sections: list[tuple[str, str, str]] = []
    current_heading = file_path.stem.replace("_", " ")
    current_page_label = "Hal. 1"
    buffer: list[str] = []

    for page_idx, page in enumerate(reader.pages, start=1):
        page_label = f"Hal. {page_idx}"
        raw_text = page.extract_text() or ""
        for raw_line in raw_text.splitlines():
            line = re.sub(r"[ \t]+", " ", raw_line).strip()
            if not line:
                continue
            if _is_pdf_heading(line):
                if buffer:
                    sections.append((current_heading, current_page_label, " ".join(buffer)))
                    buffer = []
                current_heading = line
                current_page_label = page_label
            else:
                if not buffer:
                    current_page_label = page_label
                buffer.append(line)

    if buffer:
        sections.append((current_heading, current_page_label, " ".join(buffer)))

    return _build_chunks_from_sections(
        source_file=file_path.name,
        file_type="pdf",
        sections=sections,
        max_chars=max_chars,
        overlap_chars=overlap_chars,
    )


def parse_docx_chunks(
    file_path: Path,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[DocumentChunk]:
    """Parse a DOCX document into heading-aware chunks preserving section hierarchy."""
    doc = DocxDocument(str(file_path))
    sections: list[tuple[str, str, str]] = []

    current_heading = file_path.stem.replace("_", " ")
    section_counter = 1
    buffer: list[str] = []

    def _flush() -> None:
        nonlocal section_counter, buffer
        if buffer:
            sections.append((current_heading, f"Bagian {section_counter}", "\n".join(buffer)))
            section_counter += 1
            buffer = []

    for para in doc.paragraphs:
        text = re.sub(r"[ \t]+", " ", para.text).strip()
        if not text:
            continue
        style_name = (para.style.name if para.style else "") or ""
        if style_name.startswith("Heading") or _NUMBERED_HEADING_RE.match(text):
            _flush()
            current_heading = text
        else:
            buffer.append(text)

    _flush()

    # Also extract tables if present in uploaded DOCX documents
    for table_idx, table in enumerate(doc.tables, start=1):
        rows_text: list[str] = []
        for row in table.rows:
            cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
            if any(cells):
                rows_text.append(" | ".join(cells))
        if rows_text:
            sections.append(
                (f"Tabel {table_idx}", f"Tabel {table_idx}", "\n".join(rows_text))
            )

    return _build_chunks_from_sections(
        source_file=file_path.name,
        file_type="docx",
        sections=sections,
        max_chars=max_chars,
        overlap_chars=overlap_chars,
    )


def parse_text_chunks(
    file_path: Path,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[DocumentChunk]:
    """Parse a TXT or Markdown document into heading-aware chunks."""
    raw = file_path.read_text(encoding="utf-8")
    file_type = file_path.suffix.lstrip(".").lower() or "txt"
    sections: list[tuple[str, str, str]] = []

    raw_lines = [line.strip() for line in raw.splitlines() if line.strip()]
    uses_markdown_headings = any(_MARKDOWN_HEADING_RE.match(line) for line in raw_lines)

    doc_title: str | None = None
    current_heading = file_path.stem.replace("_", " ")
    section_counter = 1
    buffer: list[str] = []

    def _flush() -> None:
        nonlocal section_counter, buffer
        if buffer:
            sections.append((current_heading, f"Bagian {section_counter}", "\n".join(buffer)))
            section_counter += 1
            buffer = []

    for line in raw_lines:
        md_match = _MARKDOWN_HEADING_RE.match(line)
        if md_match:
            _flush()
            hashes, heading_text = md_match.group(1), md_match.group(2).strip()
            if len(hashes) == 1:
                doc_title = heading_text
                current_heading = heading_text
            elif doc_title and doc_title not in heading_text:
                current_heading = f"{doc_title} — {heading_text}"
            else:
                current_heading = heading_text
        elif (
            not uses_markdown_headings
            and _NUMBERED_HEADING_RE.match(line)
            and ":" not in line
            and not line.endswith(".")
        ):
            _flush()
            current_heading = line
        else:
            buffer.append(line)

    _flush()

    return _build_chunks_from_sections(
        source_file=file_path.name,
        file_type=file_type,
        sections=sections,
        max_chars=max_chars,
        overlap_chars=overlap_chars,
    )


def parse_document_chunks(
    file_path: Path,
    max_chars: int = 900,
    overlap_chars: int = 120,
) -> list[DocumentChunk]:
    """Dispatch document parsing based on file extension."""
    if not file_path.is_file():
        raise DocumentIngestionError(f"Document file not found: {file_path}")

    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        chunks = parse_pdf_chunks(file_path, max_chars=max_chars, overlap_chars=overlap_chars)
    elif suffix == ".docx":
        chunks = parse_docx_chunks(file_path, max_chars=max_chars, overlap_chars=overlap_chars)
    elif suffix in {".txt", ".md"}:
        chunks = parse_text_chunks(file_path, max_chars=max_chars, overlap_chars=overlap_chars)
    else:
        raise DocumentIngestionError(
            f"Unsupported document format '{suffix}'. Supported: {sorted(SUPPORTED_DOC_EXTENSIONS)}"
        )

    if not chunks:
        raise DocumentIngestionError(f"No readable text chunks extracted from {file_path.name}")
    return chunks


def _deterministic_point_id(source_file: str, chunk_index: int) -> str:
    """Return a deterministic UUID string for idempotent upserts."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"neural-ops-rag::{source_file}::{chunk_index}"))


def _make_excerpt(text: str, max_len: int = 280) -> str:
    """Return a concise single-paragraph excerpt suitable for UI citations."""
    flat = re.sub(r"\s+", " ", text).strip()
    if len(flat) <= max_len:
        return flat
    return flat[: max_len - 1].rsplit(" ", 1)[0] + "…"


class QdrantHybridRepository:
    """Embedded Qdrant Local + FastEmbed Hybrid Search repository."""

    def __init__(
        self,
        storage_path: Path | str | None = None,
        collection_name: str = DEFAULT_COLLECTION_NAME,
        dense_model_name: str = DEFAULT_DENSE_MODEL,
        sparse_model_name: str = DEFAULT_SPARSE_MODEL,
    ) -> None:
        self.storage_path = Path(storage_path) if storage_path not in (None, ":memory:") else None
        self.collection_name = collection_name
        self.dense_model_name = dense_model_name
        self.sparse_model_name = sparse_model_name

        if self.storage_path is not None:
            self.storage_path.mkdir(parents=True, exist_ok=True)
            self._client = QdrantClient(path=str(self.storage_path))
        else:
            self._client = QdrantClient(":memory:")

        self._dense_model: TextEmbedding | None = None
        self._sparse_model: SparseTextEmbedding | None = None

    def __enter__(self) -> QdrantHybridRepository:
        return self

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self.close()

    def close(self) -> None:
        """Close the local Qdrant client and release any file lock."""
        self._client.close()

    @property
    def dense_model(self) -> TextEmbedding:
        if self._dense_model is None:
            self._dense_model = get_dense_embedding_model(self.dense_model_name)
        return self._dense_model

    @property
    def sparse_model(self) -> SparseTextEmbedding:
        if self._sparse_model is None:
            self._sparse_model = get_sparse_embedding_model(self.sparse_model_name)
        return self._sparse_model

    def ensure_collection(self) -> None:
        """Create the hybrid collection (named dense + BM25 sparse vectors) if absent."""
        if self._client.collection_exists(self.collection_name):
            return
        self._client.create_collection(
            collection_name=self.collection_name,
            vectors_config={
                "dense": models.VectorParams(
                    size=DEFAULT_DENSE_DIM,
                    distance=models.Distance.COSINE,
                )
            },
            sparse_vectors_config={
                "bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)
            },
        )

    def _delete_existing_source(self, source_file: str) -> None:
        """Remove prior points for `source_file` so re-ingestion stays idempotent."""
        if not self._client.collection_exists(self.collection_name):
            return
        self._client.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="source_file",
                            match=models.MatchValue(value=source_file),
                        )
                    ]
                )
            ),
        )

    def ingest_file(
        self,
        file_path: Path,
        max_chars: int = 900,
        overlap_chars: int = 120,
    ) -> int:
        """Parse, embed (dense + BM25), and idempotently upsert a single document."""
        chunks = parse_document_chunks(
            file_path=file_path,
            max_chars=max_chars,
            overlap_chars=overlap_chars,
        )
        self.ensure_collection()
        self._delete_existing_source(file_path.name)

        texts = [chunk.text for chunk in chunks]
        dense_vectors = [vec.tolist() for vec in self.dense_model.embed(texts)]
        sparse_vectors = list(self.sparse_model.embed(texts))

        points: list[models.PointStruct] = []
        for chunk, dense_vec, sparse_vec in zip(chunks, dense_vectors, sparse_vectors, strict=True):
            points.append(
                models.PointStruct(
                    id=_deterministic_point_id(chunk.source_file, chunk.chunk_index),
                    vector={
                        "dense": dense_vec,
                        "bm25": models.SparseVector(
                            indices=sparse_vec.indices.tolist(),
                            values=sparse_vec.values.tolist(),
                        ),
                    },
                    payload=chunk.to_payload(),
                )
            )

        self._client.upsert(collection_name=self.collection_name, points=points)
        return len(points)

    def ingest_directory(self, docs_dir: Path) -> dict[str, int]:
        """Ingest all supported operational documents in `docs_dir` deterministically."""
        if not docs_dir.is_dir():
            raise DocumentIngestionError(f"Documents directory not found: {docs_dir}")

        counts: dict[str, int] = {}
        files = sorted(
            p for p in docs_dir.iterdir()
            if p.is_file() and p.suffix.lower() in SUPPORTED_DOC_EXTENSIONS
        )
        for path in files:
            counts[path.name] = self.ingest_file(path)
        return counts

    def count_chunks(self) -> int:
        """Return total indexed vector points in the collection."""
        if not self._client.collection_exists(self.collection_name):
            return 0
        return int(self._client.count(collection_name=self.collection_name, exact=True).count)

    def list_sources(self) -> list[dict[str, Any]]:
        """List indexed operational documents with chunk counts and section titles."""
        if not self._client.collection_exists(self.collection_name):
            return []

        grouped: dict[str, dict[str, Any]] = {}
        sections_by_file: dict[str, list[str]] = defaultdict(list)

        offset = None
        while True:
            points, next_offset = self._client.scroll(
                collection_name=self.collection_name,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )
            for point in points:
                payload = point.payload or {}
                src = str(payload.get("source_file", "unknown"))
                if src not in grouped:
                    grouped[src] = {
                        "source_file": src,
                        "file_type": str(payload.get("file_type", "unknown")),
                        "chunk_count": 0,
                    }
                grouped[src]["chunk_count"] += 1
                sec = str(payload.get("section_title", "")).strip()
                if sec and sec not in sections_by_file[src]:
                    sections_by_file[src].append(sec)

            if next_offset is None:
                break
            offset = next_offset

        results: list[dict[str, Any]] = []
        for src in sorted(grouped):
            entry = grouped[src]
            entry["sections"] = sections_by_file[src]
            results.append(entry)
        return results

    def search(
        self,
        query: str,
        top_k: int = 5,
        mode: Literal["hybrid", "dense", "sparse"] = "hybrid",
        source_file: str | None = None,
    ) -> list[RetrievedChunk]:
        """Search indexed operational documents via Hybrid RRF, Dense-only, or Sparse BM25."""
        cleaned_query = query.strip()
        if not cleaned_query or not self._client.collection_exists(self.collection_name):
            return []

        capped_k = max(1, min(top_k, 20))
        prefetch_limit = max(capped_k * 3, 15)

        query_filter: models.Filter | None = None
        if source_file:
            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="source_file",
                        match=models.MatchValue(value=source_file),
                    )
                ]
            )

        if mode == "dense":
            dense_vec = next(iter(self.dense_model.embed([cleaned_query]))).tolist()
            response = self._client.query_points(
                collection_name=self.collection_name,
                query=dense_vec,
                using="dense",
                query_filter=query_filter,
                limit=capped_k,
                with_payload=True,
            )
        elif mode == "sparse":
            sparse_vec = next(iter(self.sparse_model.embed([cleaned_query])))
            response = self._client.query_points(
                collection_name=self.collection_name,
                query=models.SparseVector(
                    indices=sparse_vec.indices.tolist(),
                    values=sparse_vec.values.tolist(),
                ),
                using="bm25",
                query_filter=query_filter,
                limit=capped_k,
                with_payload=True,
            )
        else:
            dense_vec = next(iter(self.dense_model.embed([cleaned_query]))).tolist()
            sparse_vec = next(iter(self.sparse_model.embed([cleaned_query])))
            response = self._client.query_points(
                collection_name=self.collection_name,
                prefetch=[
                    models.Prefetch(
                        query=dense_vec,
                        using="dense",
                        filter=query_filter,
                        limit=prefetch_limit,
                    ),
                    models.Prefetch(
                        query=models.SparseVector(
                            indices=sparse_vec.indices.tolist(),
                            values=sparse_vec.values.tolist(),
                        ),
                        using="bm25",
                        filter=query_filter,
                        limit=prefetch_limit,
                    ),
                ],
                query=models.FusionQuery(fusion=models.Fusion.RRF),
                limit=capped_k,
                with_payload=True,
            )

        results: list[RetrievedChunk] = []
        for point in response.points:
            payload = point.payload or {}
            text = str(payload.get("text", ""))
            results.append(
                RetrievedChunk(
                    doc_id=str(payload.get("doc_id", "")),
                    source_file=str(payload.get("source_file", "")),
                    file_type=str(payload.get("file_type", "")),
                    section_title=str(payload.get("section_title", "")),
                    page_or_part=str(payload.get("page_or_part", "")),
                    score=float(point.score),
                    excerpt=_make_excerpt(text),
                    text=text,
                )
            )
        return results
