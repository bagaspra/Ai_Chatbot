import { Activity, Database, FileSearch, Sparkles } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { QUESTION_CATEGORIES, resolveApiBaseUrl } from "@/lib/workspace-meta.mjs";

export default function AnalyticsWorkspaceShellPage() {
  const apiBaseUrl = resolveApiBaseUrl(process.env.NEXT_PUBLIC_API_BASE_URL);

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <header className="border-b border-border bg-card/80 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-6 py-3.5">
          <div className="flex items-center gap-2.5">
            <Sparkles className="h-5 w-5 text-primary" aria-hidden="true" />
            <span className="font-semibold tracking-tight">
              Neural Operational Analytics
            </span>
            <Badge variant="secondary">v0.1.0 Foundation</Badge>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
            <Badge variant="outline" className="gap-1.5 font-normal">
              <Database className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              DuckDB OLAP (Read-Only)
            </Badge>
            <Badge variant="outline" className="gap-1.5 font-normal">
              <FileSearch className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              Hybrid Dense + BM25 RAG
            </Badge>
            <Badge variant="outline" className="gap-1.5 font-normal">
              <Activity className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              API: <code>{apiBaseUrl}</code>
            </Badge>
          </div>
        </div>
      </header>

      <div className="mx-auto grid w-full max-w-7xl flex-1 gap-6 px-6 py-8 lg:grid-cols-[260px_1fr]">
        <aside aria-label="Ringkasan kapabilitas sistem" className="space-y-4">
          <Card>
            <CardHeader className="pb-3">
              <h2 className="text-sm font-semibold tracking-tight">
                Arsitektur Aktif
              </h2>
              <CardDescription>
                Single ReAct Agent untuk investigasi lintas SQL &amp; dokumen operasional.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-2 text-xs text-muted-foreground">
              <p>1. Analitik tabel transaksi presisi tinggi</p>
              <p>2. Pencarian prosedur SOP &amp; log insiden bersitasi</p>
              <p>3. Grafik tren &amp; jejak bukti SQL transparan</p>
            </CardContent>
          </Card>
        </aside>

        <main className="flex flex-col justify-between gap-6">
          <section aria-labelledby="workspace-heading" className="space-y-6">
            <div className="space-y-2">
              <h1 id="workspace-heading" className="workspace-hero-title font-bold tracking-tight">
                AI-Powered Data Analytics Chatbot
              </h1>
              <p className="max-w-3xl text-sm text-muted-foreground">
                Tanyakan metrik operasional, bandingkan tren antar periode, telusuri
                akar peningkatan kegagalan transaksi, dan rujuk prosedur SOP dalam
                satu percakapan Bahasa Indonesia.
              </p>
            </div>

            <div className="space-y-3">
              <h2 className="text-sm font-semibold uppercase tracking-wider text-muted-foreground">
                Cakupan Pertanyaan Operasional (Kategori A–E)
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                {QUESTION_CATEGORIES.map((item) => (
                  <Card key={item.code} className="transition-colors hover:border-primary/40">
                    <CardHeader className="pb-2">
                      <div className="flex items-center justify-between gap-2">
                        <CardTitle className="text-sm">
                          Kategori {item.code} — {item.title}
                        </CardTitle>
                        <Badge variant="secondary">{item.code}</Badge>
                      </div>
                    </CardHeader>
                    <CardContent>
                      <p className="text-xs text-muted-foreground">&ldquo;{item.sample}&rdquo;</p>
                    </CardContent>
                  </Card>
                ))}
              </div>
            </div>
          </section>

          <section
            aria-label="Panel input percakapan"
            className="rounded-xl border border-border bg-card p-4 shadow-sm"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-muted-foreground">
                Workspace shell siap. Streaming percakapan SSE &amp; visualisasi interaktif
                diaktifkan pada tahapan integrasi chat berikutnya.
              </p>
              <Button variant="secondary" size="sm" disabled>
                Siap Terhubung ke Backend API
              </Button>
            </div>
          </section>
        </main>
      </div>
    </div>
  );
}
