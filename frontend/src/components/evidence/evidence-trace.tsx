"use client";

import { AlertCircle, CheckCircle2, Code2, Database, FileText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { DocCitationPayload, SQLTracePayload } from "@/lib/api-types";

interface EvidenceTraceProps {
  sqlTraces: SQLTracePayload[];
  docCitations: DocCitationPayload[];
}

function formatCellValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "number") {
    return new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 }).format(value);
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  return String(value);
}

export function EvidenceTrace({ sqlTraces, docCitations }: EvidenceTraceProps) {
  const totalCitations = docCitations.reduce(
    (sum, item) => sum + (item.citations?.length ?? 0),
    0,
  );

  if (sqlTraces.length === 0 && totalCitations === 0) {
    return null;
  }

  return (
    <div
      aria-label="Jejak bukti eksekusi SQL dan sitasi dokumen"
      className="mt-3 space-y-2 border-t border-border/70 pt-3"
    >
      {sqlTraces.length > 0 && (
        <details className="evidence-details rounded-lg border border-border/80 bg-muted/35 text-xs">
          <summary className="px-3 py-2 font-medium text-foreground hover:bg-accent/50">
            <Database className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
            <span>Jejak Eksekusi SQL ({sqlTraces.length} kueri)</span>
          </summary>

          <div className="space-y-3 border-t border-border/70 p-3">
            {sqlTraces.map((trace, idx) => {
              const previewRows = trace.rows.slice(0, 10);
              const tableLabel = trace.purpose || `Hasil kueri SQL ${idx + 1}`;
              return (
                <div
                  key={`sql-${idx}`}
                  className="space-y-2 rounded-md border border-border bg-card p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="flex items-center gap-1.5 font-medium text-foreground">
                      {trace.ok === false ? (
                        <AlertCircle
                          className="h-3.5 w-3.5 text-red-500"
                          aria-hidden="true"
                        />
                      ) : (
                        <CheckCircle2
                          className="h-3.5 w-3.5 text-emerald-500"
                          aria-hidden="true"
                        />
                      )}
                      {trace.purpose || `Kueri Analitik #${idx + 1}`}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="secondary" className="text-[10px] tabular-nums">
                        {trace.row_count} baris{trace.truncated ? " (dipangkas 50)" : ""}
                      </Badge>
                      <Badge variant="outline" className="text-[10px] tabular-nums">
                        {trace.execution_ms.toFixed(1)} ms
                      </Badge>
                    </div>
                  </div>

                  <div className="overflow-x-auto rounded-md border border-border bg-slate-50 p-2.5 font-mono text-[11px] leading-relaxed text-slate-800">
                    <div className="mb-1 flex items-center gap-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
                      <Code2 className="h-3 w-3" aria-hidden="true" />
                      <span>DuckDB Read-Only SQL</span>
                    </div>
                    <pre className="whitespace-pre-wrap break-words">{trace.sql}</pre>
                  </div>

                  {trace.error ? (
                    <p className="rounded-md border border-red-200 bg-red-50 px-2.5 py-1.5 text-red-700">
                      {trace.error}
                    </p>
                  ) : (
                    trace.columns.length > 0 &&
                    previewRows.length > 0 && (
                      <div
                        tabIndex={0}
                        role="region"
                        aria-label={tableLabel}
                        className="sql-table-wrapper rounded border border-border"
                      >
                        <table className="text-left text-[11px]">
                          <thead>
                            <tr>
                              {trace.columns.map((col) => (
                                <th
                                  key={col}
                                  scope="col"
                                  className="whitespace-nowrap border-b border-border px-2.5 py-1.5 font-semibold text-foreground"
                                >
                                  {col}
                                </th>
                              ))}
                            </tr>
                          </thead>
                          <tbody>
                            {previewRows.map((row, rIdx) => (
                              <tr
                                key={`row-${rIdx}`}
                                className="border-b border-border/50 last:border-b-0"
                              >
                                {trace.columns.map((col, cIdx) => {
                                  const formatted = formatCellValue(row[col]);
                                  if (cIdx === 0) {
                                    return (
                                      <th
                                        key={col}
                                        scope="row"
                                        className="whitespace-nowrap border-b border-border/40 px-2.5 py-1.5 font-medium text-foreground"
                                      >
                                        {formatted}
                                      </th>
                                    );
                                  }
                                  return (
                                    <td
                                      key={col}
                                      data-col-label={col}
                                      className="whitespace-nowrap border-b border-border/40 px-2.5 py-1.5 text-muted-foreground"
                                    >
                                      {formatted}
                                    </td>
                                  );
                                })}
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )
                  )}
                </div>
              );
            })}
          </div>
        </details>
      )}

      {totalCitations > 0 && (
        <details className="evidence-details rounded-lg border border-border/80 bg-muted/35 text-xs">
          <summary className="px-3 py-2 font-medium text-foreground hover:bg-accent/50">
            <FileText className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
            <span>Sitasi Dokumen Operasional &amp; SOP ({totalCitations} kutipan)</span>
          </summary>

          <div className="space-y-2.5 border-t border-border/70 p-3">
            {docCitations.map((group, gIdx) => (
              <div key={`doc-group-${gIdx}`} className="space-y-2">
                {group.query && (
                  <p className="text-[11px] text-muted-foreground">
                    Kueri pencarian:{" "}
                    <span className="font-medium text-foreground">&ldquo;{group.query}&rdquo;</span>
                  </p>
                )}
                <div className="grid gap-2">
                  {group.citations.map((cit, cIdx) => (
                    <div
                      key={`cit-${gIdx}-${cIdx}`}
                      className="rounded-md border border-border bg-card p-2.5 space-y-1.5"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-1.5">
                        <span className="font-semibold text-foreground">
                          {cit.source_file}
                        </span>
                        <div className="flex items-center gap-1.5">
                          {cit.page_or_part && (
                            <Badge variant="secondary" className="text-[10px]">
                              {cit.page_or_part}
                            </Badge>
                          )}
                          <Badge variant="outline" className="text-[10px]">
                            RRF {Number(cit.score).toFixed(3)}
                          </Badge>
                        </div>
                      </div>
                      {cit.section_title && (
                        <p className="text-[11px] font-medium text-primary">
                          {cit.section_title}
                        </p>
                      )}
                      <p className="text-[11px] leading-relaxed text-muted-foreground">
                        {cit.excerpt}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </details>
      )}
    </div>
  );
}
