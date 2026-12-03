"use client";

import { useCallback, useEffect, useId, useRef, useState } from "react";
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Database,
  FileText,
  FolderOpen,
  Loader2,
  RefreshCw,
  Upload,
  X,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { fetchSources, uploadSourceFile } from "@/lib/api-client";
import type {
  DocumentSourceItem,
  TableSourceItem,
  UploadSourceResponse,
} from "@/lib/api-types";

type ExplorerTabKey = "tables" | "documents" | "upload";

interface DataExplorerDialogProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
}

function formatSampleValue(val: unknown): string {
  if (val === null || val === undefined) {
    return "—";
  }
  if (typeof val === "number") {
    return new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 }).format(val);
  }
  return String(val);
}

export function DataExplorerDialog({
  isOpen,
  onOpenChange,
}: DataExplorerDialogProps) {
  const titleId = useId();
  const tabTablesId = useId();
  const tabDocsId = useId();
  const tabUploadId = useId();
  const uploadFormHeadingId = useId();
  const fileInputId = useId();
  const fileHelpId = useId();

  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const tabRefs = useRef<Record<ExplorerTabKey, HTMLButtonElement | null>>({
    tables: null,
    documents: null,
    upload: null,
  });

  const [activeTab, setActiveTab] = useState<ExplorerTabKey>("tables");
  const [tables, setTables] = useState<TableSourceItem[]>([]);
  const [documents, setDocuments] = useState<DocumentSourceItem[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [uploadSuccess, setUploadSuccess] = useState<UploadSourceResponse | null>(
    null,
  );

  const loadSources = useCallback(async () => {
    setIsLoading(true);
    setLoadError(null);
    try {
      const data = await fetchSources();
      setTables(data.tables ?? []);
      setDocuments(data.documents ?? []);
    } catch (err) {
      setLoadError(
        err instanceof Error
          ? err.message
          : "Tidak dapat memuat daftar sumber data dari server.",
      );
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Modal lifecycle + `closedby="any"` fallback for browsers without native closedBy
  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || typeof window === "undefined") {
      return;
    }

    const handleClose = () => {
      dialog.returnValue = "";
      onOpenChange(false);
    };
    dialog.addEventListener("close", handleClose);

    let detachLightDismiss: (() => void) | undefined;
    if (!("closedBy" in HTMLDialogElement.prototype)) {
      let pressedOutside = false;
      const isOutsideBox = (e: PointerEvent) => {
        const rect = dialog.getBoundingClientRect();
        return (
          e.clientX < rect.left ||
          e.clientX > rect.right ||
          e.clientY < rect.top ||
          e.clientY > rect.bottom
        );
      };
      const onPointerDown = (e: PointerEvent) => {
        pressedOutside = e.target === dialog && isOutsideBox(e);
      };
      const onPointerUp = (e: PointerEvent) => {
        if (pressedOutside && e.target === dialog && isOutsideBox(e)) {
          dialog.close();
        }
        pressedOutside = false;
      };
      dialog.addEventListener("pointerdown", onPointerDown);
      dialog.addEventListener("pointerup", onPointerUp);
      detachLightDismiss = () => {
        dialog.removeEventListener("pointerdown", onPointerDown);
        dialog.removeEventListener("pointerup", onPointerUp);
      };
    }

    return () => {
      dialog.removeEventListener("close", handleClose);
      detachLightDismiss?.();
    };
  }, [onOpenChange]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog || typeof window === "undefined") {
      return;
    }

    if (isOpen) {
      if (!dialog.open) {
        dialog.showModal();
      }
      void loadSources();
    } else if (dialog.open) {
      dialog.close();
    }
  }, [isOpen, loadSources]);

  function handleTabKeyDown(event: React.KeyboardEvent<HTMLDivElement>) {
    const order: ExplorerTabKey[] = ["tables", "documents", "upload"];
    const currentIndex = order.indexOf(activeTab);
    if (event.key === "ArrowRight") {
      event.preventDefault();
      const next = order[(currentIndex + 1) % order.length];
      setActiveTab(next);
      tabRefs.current[next]?.focus();
    } else if (event.key === "ArrowLeft") {
      event.preventDefault();
      const prev = order[(currentIndex - 1 + order.length) % order.length];
      setActiveTab(prev);
      tabRefs.current[prev]?.focus();
    }
  }

  async function handleUploadSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // Capture the form synchronously: React nulls `event.currentTarget` after the
    // handler yields, so reading it after `await uploadSourceFile()` throws and
    // turns a successful upload into a misleading error message.
    const formEl = event.currentTarget;
    setUploadError(null);
    setUploadSuccess(null);

    if (!selectedFile) {
      setUploadError("Pilih satu file terlebih dahulu sebelum mengunggah.");
      return;
    }

    setIsUploading(true);
    try {
      const result = await uploadSourceFile(selectedFile);
      setUploadSuccess(result);
      setSelectedFile(null);
      formEl.reset();
      await loadSources();
    } catch (err) {
      setUploadError(
        err instanceof Error ? err.message : "Gagal mengunggah sumber data.",
      );
    } finally {
      setIsUploading(false);
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      className="explorer-dialog"
      {...({ closedby: "any" } as Record<string, string>)}
    >
      <div className="flex shrink-0 items-center justify-between gap-3 px-6 pb-2.5 pt-5">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-primary/10 text-primary">
            <FolderOpen className="h-4.5 w-4.5" aria-hidden="true" />
          </div>
          <div>
            <h1 id={titleId} className="text-sm font-semibold sm:text-base">
              Data &amp; Knowledge Explorer
            </h1>
            <p className="mt-0.5 text-xs text-muted-foreground">
              Inspeksi skema tabel DuckDB, dokumen SOP/insiden Qdrant, atau unggah sumber baru
            </p>
          </div>
        </div>

        <div className="flex items-center gap-1.5">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => void loadSources()}
            disabled={isLoading}
            aria-label="Muat ulang daftar sumber"
            className="h-8 w-8 p-0 transition-transform duration-150 active:scale-95"
          >
            <RefreshCw
              className={`h-4 w-4 ${isLoading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="sm"
            autoFocus
            aria-label="Tutup jendela penjelajah data"
            onClick={() => dialogRef.current?.close()}
            className="h-8 w-8 p-0 transition-transform duration-150 active:scale-95"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </Button>
        </div>
      </div>

      <div
        role="tablist"
        aria-label="Kategori sumber pengetahuan"
        onKeyDown={handleTabKeyDown}
        className="explorer-tablist px-6 pt-1"
      >
        <button
          ref={(el) => {
            tabRefs.current.tables = el;
          }}
          type="button"
          role="tab"
          id={tabTablesId}
          aria-selected={activeTab === "tables"}
          tabIndex={activeTab === "tables" ? 0 : -1}
          onClick={() => setActiveTab("tables")}
          className="inline-flex items-center gap-1.5"
        >
          <Database className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Tabel DuckDB ({tables.length})</span>
        </button>

        <button
          ref={(el) => {
            tabRefs.current.documents = el;
          }}
          type="button"
          role="tab"
          id={tabDocsId}
          aria-selected={activeTab === "documents"}
          tabIndex={activeTab === "documents" ? 0 : -1}
          onClick={() => setActiveTab("documents")}
          className="inline-flex items-center gap-1.5"
        >
          <FileText className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Dokumen Qdrant ({documents.length})</span>
        </button>

        <button
          ref={(el) => {
            tabRefs.current.upload = el;
          }}
          type="button"
          role="tab"
          id={tabUploadId}
          aria-selected={activeTab === "upload"}
          tabIndex={activeTab === "upload" ? 0 : -1}
          onClick={() => setActiveTab("upload")}
          className="inline-flex items-center gap-1.5"
        >
          <Upload className="h-3.5 w-3.5" aria-hidden="true" />
          <span>Unggah Sumber Baru</span>
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {loadError && (
          <div className="px-5 pt-4">
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-700 dark:text-red-300"
            >
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{loadError}</span>
            </div>
          </div>
        )}

        <div
          role="tabpanel"
          aria-labelledby={tabTablesId}
          hidden={activeTab !== "tables"}
          tabIndex={activeTab === "tables" ? 0 : undefined}
        >
          <div key={activeTab === "tables" ? "tables-open" : "tables-idle"} className="chat-view-enter space-y-5 p-6">
            {isLoading && tables.length === 0 ? (
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Memuat skema tabel DuckDB...</span>
              </div>
            ) : tables.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                Belum ada tabel analitik yang dimuat di DuckDB.
              </p>
            ) : (
              tables.map((tbl) => (
                <section
                  key={tbl.table_name}
                  aria-label={`Tabel ${tbl.table_name}`}
                  className="space-y-3 rounded-xl border border-border bg-background/60 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <code className="rounded bg-primary/10 px-2 py-0.5 font-mono text-xs font-semibold text-primary">
                        {tbl.table_name}
                      </code>
                      <Badge variant="secondary">
                        {new Intl.NumberFormat("id-ID").format(tbl.row_count)} baris
                      </Badge>
                    </div>

                    {Object.entries(tbl.date_bounds).map(([col, bounds]) => (
                      <span
                        key={col}
                        className="inline-flex items-center gap-1 text-xs text-muted-foreground"
                      >
                        <Calendar className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                        <span>
                          {col}: <strong>{bounds.min}</strong> s/d{" "}
                          <strong>{bounds.max}</strong>
                        </span>
                      </span>
                    ))}
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {tbl.columns.map((col) => (
                      <span
                        key={col.name}
                        className="inline-flex items-center gap-1 rounded border border-border bg-card px-2 py-0.5 text-[11px]"
                      >
                        <span className="font-mono font-medium text-foreground">
                          {col.name}
                        </span>
                        <span className="text-muted-foreground">({col.data_type})</span>
                      </span>
                    ))}
                  </div>

                  {tbl.sample_rows.length > 0 && (
                    <div className="space-y-1.5">
                      <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                        Contoh 5 Baris Pertama
                      </p>
                      <div
                        tabIndex={0}
                        role="region"
                        aria-label={`Contoh baris tabel ${tbl.table_name}`}
                        className="sql-table-wrapper rounded-lg border border-border bg-card"
                      >
                        <table className="text-left text-[11px]">
                          <thead>
                            <tr>
                              {tbl.columns.map((col) => (
                                <th
                                  key={col.name}
                                  scope="col"
                                  className="whitespace-nowrap border-b border-border px-2.5 py-1.5 font-semibold text-foreground"
                                >
                                  {col.name}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {tbl.sample_rows.map((row, rIdx) => (
                              <tr
                                key={`sample-${rIdx}`}
                                className="border-b border-border/50 last:border-b-0"
                              >
                                {tbl.columns.map((col, cIdx) => {
                                  const val = formatSampleValue(row[col.name]);
                                  if (cIdx === 0) {
                                    return (
                                      <th
                                        key={col.name}
                                        scope="row"
                                        className="whitespace-nowrap border-b border-border/40 px-2.5 py-1.5 font-medium text-foreground"
                                      >
                                        {val}
                                      </th>
                                    );
                                  }
                                  return (
                                    <td
                                      key={col.name}
                                      data-col-label={col.name}
                                      className="whitespace-nowrap border-b border-border/40 px-2.5 py-1.5 tabular-nums text-muted-foreground"
                                    >
                                      {val}
                                    </td>
                                  );
                                })}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </section>
              ))
            )}
          </div>
        </div>

        <div
          role="tabpanel"
          aria-labelledby={tabDocsId}
          hidden={activeTab !== "documents"}
          tabIndex={activeTab === "documents" ? 0 : undefined}
        >
          <div key={activeTab === "documents" ? "docs-open" : "docs-idle"} className="chat-view-enter space-y-4 p-6">
            {isLoading && documents.length === 0 ? (
              <div className="flex items-center gap-2 text-xs text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Memuat indeks dokumen Qdrant...</span>
              </div>
            ) : documents.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                Belum ada dokumen operasional terindeks di Qdrant Local.
              </p>
            ) : (
              documents.map((doc) => (
                <article
                  key={doc.source_file}
                  className="space-y-2 rounded-xl border border-border bg-background/60 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
                      <span className="text-xs font-semibold text-foreground sm:text-sm">
                        {doc.source_file}
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="outline" className="uppercase">
                        {doc.file_type}
                      </Badge>
                      <Badge variant="secondary">{doc.chunk_count} chunk</Badge>
                    </div>
                  </div>

                  {doc.sections.length > 0 && (
                    <div className="space-y-1">
                      <p className="text-[11px] font-medium text-muted-foreground">
                        Bagian / Heading Terindeks:
                      </p>
                      <ul className="flex flex-wrap gap-1.5">
                        {doc.sections.map((sec) => (
                          <li
                            key={sec}
                            className="rounded-md border border-border bg-card px-2 py-0.5 text-[11px] text-muted-foreground"
                          >
                            {sec}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </article>
              ))
            )}
          </div>
        </div>

        <div
          role="tabpanel"
          aria-labelledby={tabUploadId}
          hidden={activeTab !== "upload"}
        >
          <div key={activeTab === "upload" ? "upload-open" : "upload-idle"} className="chat-view-enter p-6">
            <form
              method="post"
              aria-labelledby={uploadFormHeadingId}
              onSubmit={(e) => void handleUploadSubmit(e)}
              className="space-y-4 rounded-xl border border-border bg-background/60 p-5"
            >
              <div className="space-y-1">
                <h2 id={uploadFormHeadingId} className="text-sm font-semibold">
                  Tambahkan Tabel atau Dokumen Operasional Baru
                </h2>
                <p id={fileHelpId} className="text-xs text-muted-foreground">
                  Format didukung: <strong>.csv, .xlsx</strong> (otomatis masuk sebagai tabel
                  read-only di DuckDB) atau <strong>.pdf, .docx, .txt, .md</strong> (otomatis
                  di-chunk berdasarkan heading &amp; diindeks ke Qdrant Hybrid Search). Ukuran
                  maksimum <strong>10 MB</strong>.
                </p>
              </div>

              <div className="flex flex-col items-start gap-1.5">
                <label
                  htmlFor={fileInputId}
                  className="text-xs font-semibold text-foreground"
                >
                  Pilih file sumber data <span aria-hidden="true">*</span>
                </label>
                <input
                  id={fileInputId}
                  name="file"
                  type="file"
                  required
                  accept=".csv,.xlsx,.pdf,.docx,.txt,.md"
                  aria-describedby={fileHelpId}
                  aria-invalid={uploadError ? "true" : undefined}
                  onChange={(e) => {
                    setUploadError(null);
                    setUploadSuccess(null);
                    setSelectedFile(e.target.files?.[0] ?? null);
                  }}
                  className="block w-full rounded-lg border border-border bg-card px-3 py-2 text-xs text-foreground file:mr-3 file:rounded-md file:border-0 file:bg-primary file:px-3 file:py-1.5 file:text-xs file:font-semibold file:text-primary-foreground hover:file:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                />
              </div>

              {uploadError && (
                <div
                  role="alert"
                  className="chat-msg-enter flex items-center gap-2 rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-700 dark:text-red-300"
                >
                  <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{uploadError}</span>
                </div>
              )}

              {uploadSuccess && (
                <div
                  role="status"
                  className="chat-msg-enter flex items-start gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2.5 text-xs text-emerald-800 dark:text-emerald-300"
                >
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <div>
                    <p className="font-semibold">
                      Berhasil mengindeks {uploadSuccess.filename}
                    </p>
                    {uploadSuccess.source_type === "structured" ? (
                      <p>
                        Tabel DuckDB diperbarui:{" "}
                        {Object.entries(uploadSuccess.ingested_tables)
                          .map(([t, cnt]) => `${t} (${cnt} baris)`)
                          .join(", ")}
                        . Agen kini dapat langsung menjalankan SQL terhadap tabel ini.
                      </p>
                    ) : (
                      <p>
                        Tersimpan sebagai {uploadSuccess.chunk_count} chunk vektor hybrid
                        (Dense + BM25) di Qdrant Local. Agen kini dapat mengutip dokumen ini.
                      </p>
                    )}
                  </div>
                </div>
              )}

              <div className="flex items-center justify-end gap-2 pt-1">
                <Button
                  type="submit"
                  size="sm"
                  disabled={isUploading}
                  className="gap-1.5 text-xs"
                >
                  {isUploading ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                      <span>Mengindeks...</span>
                    </>
                  ) : (
                    <>
                      <Upload className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Unggah &amp; Indeks Sekarang</span>
                    </>
                  )}
                </Button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </dialog>
  );
}
