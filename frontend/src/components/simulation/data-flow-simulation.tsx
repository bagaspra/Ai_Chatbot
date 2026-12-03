"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpDown,
  BarChart3,
  Binary,
  BookOpen,
  Bot,
  Check,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileCheck2,
  FileSpreadsheet,
  FolderKanban,
  HardDrive,
  Layers,
  MessageSquareText,
  Monitor,
  RotateCcw,
  Scissors,
  Server,
  ShieldCheck,
  Workflow,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DATASET_STEPS,
  DATASET_SUMMARY,
  SIMULATION_QUESTION,
  SIMULATION_STEPS,
  type SimulationMode,
  type SimulationNodeId,
} from "@/lib/simulation-steps";
import { cn } from "@/lib/utils";

interface NodeCardProps {
  nodeId: SimulationNodeId;
  title: string;
  subtitle: string;
  icon: React.ReactNode;
  activeNode: SimulationNodeId;
  secondaryNode?: SimulationNodeId;
  visitedNodes: Set<SimulationNodeId>;
  stepKey: number;
  onSelect: (nodeId: SimulationNodeId) => void;
  compact?: boolean;
}

function FlowNodeCard({
  nodeId,
  title,
  subtitle,
  icon,
  activeNode,
  secondaryNode,
  visitedNodes,
  stepKey,
  onSelect,
  compact = false,
}: NodeCardProps) {
  const isActive = activeNode === nodeId;
  const isSecondary = secondaryNode === nodeId;
  const isVisited = visitedNodes.has(nodeId) && !isActive && !isSecondary;

  return (
    <button
      key={isActive ? `${nodeId}-active-${stepKey}` : nodeId}
      type="button"
      onClick={() => onSelect(nodeId)}
      aria-current={isActive ? "step" : undefined}
      className={cn(
        "group relative flex w-full flex-col justify-center rounded-xl border text-left transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        compact ? "p-2.5" : "px-3.5 py-3",
        isActive
          ? "sim-node-active border-primary bg-primary/[0.08] shadow-sm ring-1 ring-primary/35"
          : isSecondary
            ? "border-amber-400/80 bg-amber-50/80 ring-1 ring-amber-300/60"
            : isVisited
              ? "border-emerald-300/80 bg-emerald-50/40 hover:border-emerald-400"
              : "border-border bg-card hover:border-primary/40 hover:bg-accent/40",
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <div
          className={cn(
            "flex shrink-0 items-center justify-center rounded-lg border transition-colors",
            compact ? "h-6 w-6" : "h-7 w-7",
            isActive
              ? "border-primary/30 bg-primary text-primary-foreground"
              : isSecondary
                ? "border-amber-300 bg-amber-500 text-white"
                : isVisited
                  ? "border-emerald-200 bg-emerald-100 text-emerald-700"
                  : "border-border bg-muted text-muted-foreground group-hover:text-foreground",
          )}
        >
          {icon}
        </div>

        {isActive ? (
          <span className="rounded-full bg-primary px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-primary-foreground">
            Aktif
          </span>
        ) : isSecondary ? (
          <span className="rounded-full bg-amber-500 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">
            Sync
          </span>
        ) : isVisited ? (
          <span
            className="flex h-4 w-4 items-center justify-center rounded-full bg-emerald-100 text-emerald-700"
            aria-label="Sudah dilewati"
          >
            <Check className="h-2.5 w-2.5" aria-hidden="true" />
          </span>
        ) : null}
      </div>

      <div className="mt-2 min-w-0">
        <div
          className={cn(
            "truncate font-semibold tracking-tight",
            compact ? "text-xs" : "text-[13px]",
            isActive ? "text-primary" : "text-foreground",
          )}
        >
          {title}
        </div>
        <p className="mt-0.5 line-clamp-2 text-[11px] leading-snug text-muted-foreground">
          {subtitle}
        </p>
      </div>
    </button>
  );
}

function HorizontalConnector({ active }: { active: boolean }) {
  return (
    <div
      className="hidden items-center justify-center lg:flex"
      aria-hidden="true"
    >
      <div className="relative flex w-8 items-center justify-center">
        <div
          className={cn(
            "h-[2px] w-full rounded-full transition-colors duration-200",
            active ? "bg-primary/60" : "bg-border",
          )}
        />
        {active ? (
          <span className="sim-flow-dot absolute h-2 w-2 rounded-full bg-primary shadow-[0_0_8px_hsl(var(--primary))]" />
        ) : null}
        <ArrowRight
          className={cn(
            "absolute -right-1 h-3.5 w-3.5 transition-colors duration-200",
            active ? "text-primary" : "text-muted-foreground/60",
          )}
        />
      </div>
    </div>
  );
}

export function DataFlowSimulation() {
  const [mode, setMode] = useState<SimulationMode>("query");
  const [stepIndex, setStepIndex] = useState(0);
  const [direction, setDirection] = useState<"next" | "prev">("next");

  const activeSteps = mode === "query" ? SIMULATION_STEPS : DATASET_STEPS;
  const safeIndex = Math.min(stepIndex, activeSteps.length - 1);
  const totalSteps = activeSteps.length;
  const currentStep = activeSteps[safeIndex];

  const handleModeChange = useCallback((nextMode: SimulationMode) => {
    setMode((prev) => {
      if (prev === nextMode) return prev;
      setDirection("next");
      setStepIndex(0);
      return nextMode;
    });
  }, []);

  const visitedNodes = useMemo(() => {
    const visited = new Set<SimulationNodeId>();
    for (let i = 0; i <= safeIndex; i++) {
      visited.add(activeSteps[i].activeNode);
      if (activeSteps[i].secondaryNode) {
        visited.add(activeSteps[i].secondaryNode!);
      }
    }
    return visited;
  }, [activeSteps, safeIndex]);

  const handlePrev = useCallback(() => {
    setDirection("prev");
    setStepIndex((prev) => Math.max(0, prev - 1));
  }, []);

  const handleNext = useCallback(() => {
    setDirection("next");
    setStepIndex((prev) => Math.min(totalSteps - 1, prev + 1));
  }, [totalSteps]);

  const handleReset = useCallback(() => {
    setDirection("prev");
    setStepIndex(0);
  }, []);

  const handleSelectNode = useCallback(
    (nodeId: SimulationNodeId) => {
      const nextIdx = activeSteps.findIndex(
        (s, idx) =>
          idx > safeIndex &&
          (s.activeNode === nodeId || s.secondaryNode === nodeId),
      );
      if (nextIdx !== -1) {
        setDirection("next");
        setStepIndex(nextIdx);
        return;
      }
      const firstIdx = activeSteps.findIndex(
        (s) => s.activeNode === nodeId || s.secondaryNode === nodeId,
      );
      if (firstIdx !== -1) {
        setDirection(firstIdx >= safeIndex ? "next" : "prev");
        setStepIndex(firstIdx);
      }
    },
    [activeSteps, safeIndex],
  );

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (
        event.target instanceof HTMLInputElement ||
        event.target instanceof HTMLTextAreaElement
      ) {
        return;
      }
      if (event.key === "ArrowRight") {
        event.preventDefault();
        handleNext();
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        handlePrev();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [handleNext, handlePrev]);

  const progressPct = Math.round(((safeIndex + 1) / totalSteps) * 100);

  const isQueryLoopActive = [
    "agent",
    "sqlite",
    "duckdb",
    "qdrant",
    "chart",
  ].includes(currentStep.activeNode);
  const isToolLoopConnectorActive =
    currentStep.activeConnector === "agent-tools" ||
    currentStep.activeConnector === "tools-agent";

  const isDatasetTracksActive = [
    "duckdb_ingest",
    "schema_grounding",
    "doc_chunking",
    "fastembed",
    "qdrant_store",
  ].includes(currentStep.activeNode);

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      {/* Compact Sticky Header with Mode Switcher */}
      <header className="sticky top-0 z-20 border-b border-border bg-card/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2.5 px-4 py-2.5 sm:px-6">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2.5">
              <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
                <Workflow className="h-4 w-4" aria-hidden="true" />
              </div>
              <span className="text-sm font-semibold tracking-tight text-foreground sm:text-[15px]">
                Simulation
              </span>
            </div>

            {/* Mode Switcher in Navbar */}
            <div
              role="tablist"
              aria-label="Pilih mode simulasi aliran data"
              className="inline-flex items-center rounded-lg border border-border bg-muted/70 p-0.5"
            >
              <button
                type="button"
                role="tab"
                aria-selected={mode === "query"}
                onClick={() => handleModeChange("query")}
                className={cn(
                  "inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-all",
                  mode === "query"
                    ? "bg-card text-primary shadow-xs ring-1 ring-border/80"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                <MessageSquareText className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Alur Pertanyaan</span>
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "dataset"}
                onClick={() => handleModeChange("dataset")}
                className={cn(
                  "inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-xs font-medium transition-all",
                  mode === "dataset"
                    ? "bg-card text-primary shadow-xs ring-1 ring-border/80"
                    : "text-muted-foreground hover:text-foreground",
                )}
              >
                <FolderKanban className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Alur Dataset</span>
              </button>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden text-xs text-muted-foreground md:inline">
              Navigasi:{" "}
              <kbd className="rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px]">
                ←
              </kbd>{" "}
              <kbd className="rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px]">
                →
              </kbd>
            </span>
            <Link
              href="/"
              className="inline-flex h-7 items-center gap-1.5 rounded-md border border-border bg-card px-2.5 text-xs font-medium text-foreground shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-colors hover:bg-accent"
            >
              <ArrowLeft className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Kembali ke Chat</span>
            </Link>
          </div>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-4 px-4 py-4 sm:px-6">
        {/* Compact Banner & Step Controls */}
        <section className="rounded-xl border border-border bg-card px-4 py-3.5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
          <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium text-muted-foreground">
                {mode === "query"
                  ? "Simulasi Alur Pertanyaan User"
                  : "Simulasi Persiapan & Indexing Dataset"}
              </p>
              <p className="mt-0.5 text-sm font-semibold text-foreground">
                {mode === "query"
                  ? `"${SIMULATION_QUESTION}"`
                  : DATASET_SUMMARY}
              </p>
            </div>

            <div className="flex shrink-0 items-center gap-2">
              <span className="mr-1 text-xs font-medium tabular-nums text-muted-foreground">
                Langkah{" "}
                <strong className="text-foreground">{currentStep.id}</strong> /{" "}
                {totalSteps}
              </span>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleReset}
                disabled={safeIndex === 0}
                aria-label="Reset simulasi"
                className="h-8 w-8 p-0"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handlePrev}
                disabled={safeIndex === 0}
                className="h-8 gap-1 px-3 text-xs font-medium"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Prev</span>
              </Button>
              <Button
                type="button"
                size="sm"
                onClick={handleNext}
                disabled={safeIndex === totalSteps - 1}
                className="h-8 gap-1 px-3.5 text-xs font-medium shadow-sm"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          </div>

          <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-muted">
            <div
              className="h-full rounded-full bg-primary transition-all duration-300 ease-out"
              style={{ width: `${progressPct}%` }}
            />
          </div>
        </section>

        {/* HORIZONTAL ARCHITECTURE FLOW DIAGRAM */}
        <section
          key={mode}
          aria-label="Diagram Aliran Data Horizontal"
          className="tab-panel-enter rounded-xl border border-border bg-card p-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)]"
        >
          {mode === "query" ? (
            <div className="grid items-center gap-2.5 lg:grid-cols-[minmax(0,0.85fr)_auto_minmax(0,0.85fr)_auto_minmax(0,2.4fr)_auto_minmax(0,0.9fr)]">
              <FlowNodeCard
                nodeId="frontend"
                title="1. Next.js UI"
                subtitle="Input pertanyaan & buka stream SSE"
                icon={<Monitor className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                stepKey={safeIndex}
                onSelect={handleSelectNode}
              />

              <HorizontalConnector
                active={currentStep.activeConnector === "ui-api"}
              />

              <FlowNodeCard
                nodeId="fastapi"
                title="2. FastAPI SSE"
                subtitle="Validasi request & pilih DeepSeek / OpenRouter"
                icon={<Server className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                stepKey={safeIndex}
                onSelect={handleSelectNode}
              />

              <HorizontalConnector
                active={currentStep.activeConnector === "api-graph"}
              />

              <div
                className={cn(
                  "flex flex-col justify-between rounded-xl border-2 border-dashed p-3 transition-colors duration-200",
                  isQueryLoopActive
                    ? "border-primary/45 bg-primary/[0.025]"
                    : "border-border bg-muted/20",
                )}
              >
                <div className="mb-2 flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-primary">
                    <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
                    3. LangGraph ReAct Loop (agent ↔ tools)
                  </span>
                </div>

                <div className="grid gap-2 sm:grid-cols-[1.35fr_1fr]">
                  <FlowNodeCard
                    nodeId="agent"
                    title="ReAct Agent (LLM)"
                    subtitle="Penalaran & pilih tool"
                    icon={<Bot className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    stepKey={safeIndex}
                    onSelect={handleSelectNode}
                    compact
                  />
                  <FlowNodeCard
                    nodeId="sqlite"
                    title="SqliteSaver"
                    subtitle="Memori per thread_id"
                    icon={<HardDrive className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    stepKey={safeIndex}
                    onSelect={handleSelectNode}
                    compact
                  />
                </div>

                <div className="my-1.5 flex items-center justify-center">
                  <span
                    className={cn(
                      "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[10px] font-medium transition-all duration-200",
                      isToolLoopConnectorActive
                        ? "bg-primary/15 text-primary ring-1 ring-primary/25"
                        : "text-muted-foreground",
                    )}
                  >
                    <ArrowUpDown className="h-3 w-3" aria-hidden="true" />
                    {currentStep.activeConnector === "tools-agent"
                      ? "Hasil tool kembali ke Agent"
                      : "Panggil tool & terima bukti"}
                  </span>
                </div>

                <div className="grid gap-2 sm:grid-cols-3">
                  <FlowNodeCard
                    nodeId="duckdb"
                    title="DuckDB SQL"
                    subtitle="Query read-only"
                    icon={<Database className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    stepKey={safeIndex}
                    onSelect={handleSelectNode}
                    compact
                  />
                  <FlowNodeCard
                    nodeId="qdrant"
                    title="Qdrant RAG"
                    subtitle="Dense + BM25"
                    icon={<BookOpen className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    stepKey={safeIndex}
                    onSelect={handleSelectNode}
                    compact
                  />
                  <FlowNodeCard
                    nodeId="chart"
                    title="Chart JSON"
                    subtitle="Spec Recharts"
                    icon={<BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    stepKey={safeIndex}
                    onSelect={handleSelectNode}
                    compact
                  />
                </div>
              </div>

              <HorizontalConnector
                active={currentStep.activeConnector === "graph-ui"}
              />

              <FlowNodeCard
                nodeId="response"
                title="4. Layar User"
                subtitle="Jawaban, grafik, sitasi [1] & SQL"
                icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                stepKey={safeIndex}
                onSelect={handleSelectNode}
              />
            </div>
          ) : (
            <div className="grid items-center gap-2.5 lg:grid-cols-[minmax(0,0.85fr)_auto_minmax(0,0.85fr)_auto_minmax(0,2.55fr)_auto_minmax(0,0.85fr)]">
              {/* 1. Raw Dataset Sources */}
              <FlowNodeCard
                nodeId="raw_files"
                title="1. Sumber Dataset"
                subtitle="CSV / XLSX & PDF / DOCX / TXT"
                icon={<FileSpreadsheet className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                stepKey={safeIndex}
                onSelect={handleSelectNode}
              />

              <HorizontalConnector
                active={currentStep.activeConnector === "raw-validator"}
              />

              {/* 2. File Validator & Router */}
              <FlowNodeCard
                nodeId="validator"
                title="2. Validasi & Routing"
                subtitle="Cek format, <= 10 MB & pisah jalur"
                icon={<FileCheck2 className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                stepKey={safeIndex}
                onSelect={handleSelectNode}
              />

              <HorizontalConnector
                active={currentStep.activeConnector === "validator-tracks"}
              />

              {/* 3. Dual-Track Processing Container */}
              <div
                className={cn(
                  "flex flex-col gap-2.5 rounded-xl border-2 border-dashed p-3 transition-colors duration-200",
                  isDatasetTracksActive
                    ? "border-primary/45 bg-primary/[0.025]"
                    : "border-border bg-muted/20",
                )}
              >
                {/* Upper Track: Structured Data */}
                <div>
                  <div className="mb-1.5 flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-primary">
                      <Database className="h-3 w-3" aria-hidden="true" />
                      Jalur Tabel Terstruktur (CSV / Excel)
                    </span>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2">
                    <FlowNodeCard
                      nodeId="duckdb_ingest"
                      title="3. Ingest DuckDB"
                      subtitle="Konversi jadi tabel kolumnar OLAP"
                      icon={<Database className="h-3.5 w-3.5" aria-hidden="true" />}
                      activeNode={currentStep.activeNode}
                      secondaryNode={currentStep.secondaryNode}
                      visitedNodes={visitedNodes}
                      stepKey={safeIndex}
                      onSelect={handleSelectNode}
                      compact
                    />
                    <FlowNodeCard
                      nodeId="schema_grounding"
                      title="4. Schema Grounding"
                      subtitle="Ekstrak kolom, tanggal & kategori"
                      icon={<Layers className="h-3.5 w-3.5" aria-hidden="true" />}
                      activeNode={currentStep.activeNode}
                      secondaryNode={currentStep.secondaryNode}
                      visitedNodes={visitedNodes}
                      stepKey={safeIndex}
                      onSelect={handleSelectNode}
                      compact
                    />
                  </div>
                </div>

                {/* Lower Track: Unstructured Documents */}
                <div className="border-t border-border/70 pt-2">
                  <div className="mb-1.5 flex items-center justify-between">
                    <span className="inline-flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-primary">
                      <BookOpen className="h-3 w-3" aria-hidden="true" />
                      Jalur Dokumen Teks (PDF / DOCX / TXT)
                    </span>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-3">
                    <FlowNodeCard
                      nodeId="doc_chunking"
                      title="5. Heading Chunking"
                      subtitle="Potong teks + wariskan judul"
                      icon={<Scissors className="h-3.5 w-3.5" aria-hidden="true" />}
                      activeNode={currentStep.activeNode}
                      secondaryNode={currentStep.secondaryNode}
                      visitedNodes={visitedNodes}
                      stepKey={safeIndex}
                      onSelect={handleSelectNode}
                      compact
                    />
                    <FlowNodeCard
                      nodeId="fastembed"
                      title="6. FastEmbed Lokal"
                      subtitle="Dense 384d + Sparse BM25"
                      icon={<Binary className="h-3.5 w-3.5" aria-hidden="true" />}
                      activeNode={currentStep.activeNode}
                      secondaryNode={currentStep.secondaryNode}
                      visitedNodes={visitedNodes}
                      stepKey={safeIndex}
                      onSelect={handleSelectNode}
                      compact
                    />
                    <FlowNodeCard
                      nodeId="qdrant_store"
                      title="7. Qdrant Storage"
                      subtitle="Simpan vektor + metadata sitasi"
                      icon={<BookOpen className="h-3.5 w-3.5" aria-hidden="true" />}
                      activeNode={currentStep.activeNode}
                      secondaryNode={currentStep.secondaryNode}
                      visitedNodes={visitedNodes}
                      stepKey={safeIndex}
                      onSelect={handleSelectNode}
                      compact
                    />
                  </div>
                </div>
              </div>

              <HorizontalConnector
                active={currentStep.activeConnector === "tracks-ready"}
              />

              {/* 4. Ready in Agent */}
              <FlowNodeCard
                nodeId="agent_ready"
                title="8. Siap Dipakai AI"
                subtitle="Langsung aktif tanpa restart server"
                icon={<Bot className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                stepKey={safeIndex}
                onSelect={handleSelectNode}
              />
            </div>
          )}
        </section>

        {/* SIMPLIFIED STEP DETAIL CARD */}
        <section
          key={`${mode}-${currentStep.id}-${direction}`}
          aria-label="Penjelasan Langkah Aktif"
          className={cn(
            "flex flex-col gap-4 rounded-xl border border-border bg-card p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]",
            direction === "next" ? "sim-panel-next" : "sim-panel-prev",
          )}
        >
          {/* Step Title + Route */}
          <div className="flex flex-col gap-2 border-b border-border pb-3.5 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-semibold text-primary">
                {currentStep.id}. {currentStep.phase}
              </span>
              <h1 className="text-base font-semibold tracking-tight text-foreground sm:text-lg">
                {currentStep.title}
              </h1>
            </div>

            <div className="inline-flex flex-wrap items-center gap-1.5 text-xs">
              <span className="rounded-md bg-muted px-2 py-0.5 font-medium text-foreground">
                {currentStep.fromLabel}
              </span>
              <ArrowRight
                className="h-3.5 w-3.5 text-primary"
                aria-hidden="true"
              />
              <span className="rounded-md bg-primary/10 px-2 py-0.5 font-semibold text-primary">
                {currentStep.toLabel}
              </span>
            </div>
          </div>

          {/* Side-by-side Input -> Output Transformation */}
          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-xl border border-border bg-muted/25 p-3.5">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Input - {currentStep.inputLabel}
              </span>
              <pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-words rounded-lg border border-border/80 bg-card p-3 font-mono text-xs leading-relaxed text-foreground">
                {currentStep.inputPayload}
              </pre>
            </div>

            <div className="rounded-xl border border-primary/25 bg-primary/[0.03] p-3.5">
              <span className="text-[11px] font-semibold uppercase tracking-wide text-primary">
                Output - {currentStep.outputLabel}
              </span>
              <pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-words rounded-lg border border-primary/20 bg-card p-3 font-mono text-xs leading-relaxed text-foreground">
                {currentStep.outputPayload}
              </pre>
            </div>
          </div>

          {/* Side-by-side Purpose & Guardrail */}
          <div className="grid gap-3 md:grid-cols-2">
            <div className="rounded-xl border border-border bg-background p-3.5">
              <h2 className="text-xs font-semibold uppercase tracking-wide text-foreground">
                Gunanya Proses Ini
              </h2>
              <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">
                {currentStep.purpose}
              </p>
            </div>

            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-3.5">
              <div className="flex items-start gap-2">
                <ShieldCheck
                  className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700"
                  aria-hidden="true"
                />
                <div>
                  <h2 className="text-xs font-semibold uppercase tracking-wide text-emerald-900">
                    Poin Penting &amp; Guardrail
                  </h2>
                  <p className="mt-1.5 text-sm leading-relaxed text-emerald-900/90">
                    {currentStep.guardrailNote}
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>
    </div>
  );
}
