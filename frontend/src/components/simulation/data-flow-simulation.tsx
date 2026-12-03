"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowDown,
  ArrowLeft,
  ArrowRight,
  BarChart3,
  BookOpen,
  Bot,
  Check,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileCode2,
  HardDrive,
  Monitor,
  RotateCcw,
  Server,
  ShieldCheck,
  Workflow,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  SIMULATION_QUESTION,
  SIMULATION_STEPS,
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
  onSelect,
  compact = false,
}: NodeCardProps) {
  const isActive = activeNode === nodeId;
  const isSecondary = secondaryNode === nodeId;
  const isVisited = visitedNodes.has(nodeId) && !isActive && !isSecondary;

  return (
    <button
      type="button"
      onClick={() => onSelect(nodeId)}
      aria-current={isActive ? "step" : undefined}
      className={cn(
        "group relative flex w-full items-start gap-2.5 rounded-xl border text-left transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        compact ? "p-2.5" : "px-3.5 py-3",
        isActive
          ? "sim-node-active border-primary bg-primary/[0.07] shadow-sm ring-1 ring-primary/30"
          : isSecondary
            ? "border-amber-400/80 bg-amber-50/80 shadow-xs ring-1 ring-amber-300/60"
            : isVisited
              ? "border-emerald-300/80 bg-emerald-50/40 hover:border-emerald-400"
              : "border-border bg-card hover:border-primary/40 hover:bg-accent/40",
      )}
    >
      <div
        className={cn(
          "mt-0.5 flex shrink-0 items-center justify-center rounded-lg border transition-colors",
          compact ? "h-7 w-7" : "h-8 w-8",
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

      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <span
            className={cn(
              "truncate font-semibold tracking-tight",
              compact ? "text-xs" : "text-[13px]",
              isActive ? "text-primary" : "text-foreground",
            )}
          >
            {title}
          </span>
          {isActive ? (
            <span className="shrink-0 rounded-full bg-primary px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-primary-foreground">
              Aktif
            </span>
          ) : isSecondary ? (
            <span className="shrink-0 rounded-full bg-amber-500 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-white">
              Sync
            </span>
          ) : isVisited ? (
            <span
              className="flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-emerald-100 text-emerald-700"
              aria-label="Sudah dilewati"
            >
              <Check className="h-2.5 w-2.5" aria-hidden="true" />
            </span>
          ) : null}
        </div>
        <p className="mt-0.5 text-[11px] leading-snug text-muted-foreground">
          {subtitle}
        </p>
      </div>
    </button>
  );
}

function FlowConnector({
  active,
  label,
}: {
  active: boolean;
  label?: string;
}) {
  return (
    <div className="flex flex-col items-center py-1">
      <div
        className={cn(
          "flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-medium transition-colors",
          active
            ? "bg-primary/10 text-primary"
            : "text-muted-foreground/75",
        )}
      >
        <ArrowDown
          className={cn(
            "h-3.5 w-3.5 transition-transform duration-200",
            active && "translate-y-0.5 text-primary",
          )}
          aria-hidden="true"
        />
        {label ? <span>{label}</span> : null}
      </div>
    </div>
  );
}

export function DataFlowSimulation() {
  const [stepIndex, setStepIndex] = useState(0);
  const totalSteps = SIMULATION_STEPS.length;
  const currentStep = SIMULATION_STEPS[stepIndex];

  const visitedNodes = useMemo(() => {
    const visited = new Set<SimulationNodeId>();
    for (let i = 0; i <= stepIndex; i++) {
      visited.add(SIMULATION_STEPS[i].activeNode);
      if (SIMULATION_STEPS[i].secondaryNode) {
        visited.add(SIMULATION_STEPS[i].secondaryNode!);
      }
    }
    return visited;
  }, [stepIndex]);

  const handlePrev = useCallback(() => {
    setStepIndex((prev) => Math.max(0, prev - 1));
  }, []);

  const handleNext = useCallback(() => {
    setStepIndex((prev) => Math.min(totalSteps - 1, prev + 1));
  }, [totalSteps]);

  const handleReset = useCallback(() => {
    setStepIndex(0);
  }, []);

  const handleSelectNode = useCallback(
    (nodeId: SimulationNodeId) => {
      // Find next occurrence of this node after current step, or first occurrence
      const nextIdx = SIMULATION_STEPS.findIndex(
        (s, idx) =>
          idx > stepIndex &&
          (s.activeNode === nodeId || s.secondaryNode === nodeId),
      );
      if (nextIdx !== -1) {
        setStepIndex(nextIdx);
        return;
      }
      const firstIdx = SIMULATION_STEPS.findIndex(
        (s) => s.activeNode === nodeId || s.secondaryNode === nodeId,
      );
      if (firstIdx !== -1) {
        setStepIndex(firstIdx);
      }
    },
    [stepIndex],
  );

  // Keyboard navigation (ArrowLeft / ArrowRight) for effortless live presentations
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

  const progressPct = Math.round(((stepIndex + 1) / totalSteps) * 100);

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      {/* Sticky Top Navbar matching ChatWorkspace */}
      <header className="sticky top-0 z-20 border-b border-border bg-card/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2.5 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
              <Workflow className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold tracking-tight text-foreground sm:text-[15px]">
                Data Flow Simulation
              </span>
              <span className="hidden rounded-full border border-border bg-muted px-2 py-0.5 text-[11px] font-medium text-muted-foreground sm:inline-flex">
                End-to-End ReAct Walkthrough
              </span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <span className="hidden text-xs text-muted-foreground md:inline">
              Gunakan tombol{" "}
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

      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-5 px-4 py-5 sm:px-6">
        {/* Scenario Question & Navigation Controls */}
        <section className="rounded-xl border border-border bg-card p-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
          <div className="flex flex-col gap-3.5 lg:flex-row lg:items-center lg:justify-between">
            <div className="min-w-0 flex-1">
              <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-wider text-primary">
                <span>Skenario Simulasi — Investigasi Akar Masalah (SQL + RAG + Chart)</span>
              </div>
              <p className="mt-1 text-sm font-medium text-foreground sm:text-[15px]">
                &ldquo;{SIMULATION_QUESTION}&rdquo;
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handleReset}
                disabled={stepIndex === 0}
                className="h-8 gap-1.5 px-2.5 text-xs"
              >
                <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Reset</span>
              </Button>
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handlePrev}
                disabled={stepIndex === 0}
                className="h-8 gap-1 px-3 text-xs font-medium"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Prev</span>
              </Button>
              <Button
                type="button"
                size="sm"
                onClick={handleNext}
                disabled={stepIndex === totalSteps - 1}
                className="h-8 gap-1 px-3.5 text-xs font-medium shadow-sm"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          </div>

          {/* Stepper Progress Bar */}
          <div className="mt-4">
            <div className="mb-2 flex items-center justify-between text-xs">
              <span className="font-medium text-foreground">
                Langkah {currentStep.id} dari {totalSteps}:{" "}
                <span className="text-primary">{currentStep.phase}</span>
              </span>
              <span className="tabular-nums text-muted-foreground">
                {progressPct}%
              </span>
            </div>
            <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
              <div
                className="h-full rounded-full bg-primary transition-all duration-300 ease-out"
                style={{ width: `${progressPct}%` }}
              />
            </div>

            {/* Clickable Step Dots */}
            <div className="mt-3 flex flex-wrap gap-1.5">
              {SIMULATION_STEPS.map((step, idx) => {
                const isCurrent = idx === stepIndex;
                const isDone = idx < stepIndex;
                return (
                  <button
                    key={step.id}
                    type="button"
                    onClick={() => setStepIndex(idx)}
                    className={cn(
                      "inline-flex h-7 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium transition-all",
                      isCurrent
                        ? "border-primary bg-primary text-primary-foreground shadow-xs"
                        : isDone
                          ? "border-emerald-200 bg-emerald-50 text-emerald-800 hover:border-emerald-300"
                          : "border-border bg-background text-muted-foreground hover:border-primary/40 hover:text-foreground",
                    )}
                  >
                    <span className="tabular-nums">{step.id}</span>
                    <span className="hidden sm:inline">
                      {step.phase.replace(/^\d+\.\s*/, "")}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>
        </section>

        {/* Main Two-Column Interactive Workspace */}
        <div className="grid flex-1 gap-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
          {/* LEFT: Interactive Architecture Diagram */}
          <section
            aria-label="Diagram Aliran Data Sistem"
            className="flex flex-col rounded-xl border border-border bg-card p-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)]"
          >
            <div className="mb-3 flex items-center justify-between">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Peta Aliran Data (Klik Node untuk Lompat)
              </h2>
              <span className="text-[11px] text-muted-foreground">
                Single ReAct Loop
              </span>
            </div>

            <div className="flex flex-1 flex-col justify-between">
              {/* 1. Frontend */}
              <FlowNodeCard
                nodeId="frontend"
                title="1. Next.js UI (Browser)"
                subtitle="Composer pertanyaan, pilihan provider, SSE client"
                icon={<Monitor className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                onSelect={handleSelectNode}
              />

              <FlowConnector
                active={currentStep.id === 2}
                label="POST /api/chat/stream (SSE)"
              />

              {/* 2. FastAPI */}
              <FlowNodeCard
                nodeId="fastapi"
                title="2. FastAPI SSE Gateway"
                subtitle="Validasi Pydantic, routing DeepSeek/OpenRouter, step-buffer"
                icon={<Server className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                onSelect={handleSelectNode}
              />

              <FlowConnector
                active={currentStep.id === 3}
                label="Jalankan thread_id di LangGraph"
              />

              {/* 3. LangGraph Cyclic ReAct Loop Container */}
              <div
                className={cn(
                  "rounded-xl border-2 border-dashed p-3 transition-colors duration-200",
                  ["agent", "sqlite", "duckdb", "qdrant", "chart"].includes(
                    currentStep.activeNode,
                  )
                    ? "border-primary/45 bg-primary/[0.025]"
                    : "border-border bg-muted/25",
                )}
              >
                <div className="mb-2.5 flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-primary">
                    <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
                    LangGraph StateGraph (agent ↔ tools)
                  </span>
                  <span className="rounded-full bg-background px-2 py-0.5 text-[10px] font-medium text-muted-foreground ring-1 ring-border">
                    Maks 6 putaran
                  </span>
                </div>

                {/* Agent + SqliteSaver Row */}
                <div className="grid gap-2 sm:grid-cols-[1.45fr_1fr]">
                  <FlowNodeCard
                    nodeId="agent"
                    title="3. ReAct Agent (LLM)"
                    subtitle="Mikir & pilih tool (DeepSeek / OpenRouter)"
                    icon={<Bot className="h-4 w-4" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    onSelect={handleSelectNode}
                    compact
                  />
                  <FlowNodeCard
                    nodeId="sqlite"
                    title="SqliteSaver"
                    subtitle="Memori percakapan per thread_id"
                    icon={<HardDrive className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    onSelect={handleSelectNode}
                    compact
                  />
                </div>

                <FlowConnector
                  active={[4, 5, 6, 7].includes(currentStep.id)}
                  label={
                    currentStep.id === 5
                      ? "Observation kembali ke Agent (Putaran #2)"
                      : "Eksekusi Tool & Kembalikan Bukti"
                  }
                />

                {/* 3 Orthogonal Tools */}
                <div className="grid gap-2 sm:grid-cols-3">
                  <FlowNodeCard
                    nodeId="duckdb"
                    title="Tool 1: SQL"
                    subtitle="DuckDB Read-Only (15.200 baris)"
                    icon={<Database className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    onSelect={handleSelectNode}
                    compact
                  />
                  <FlowNodeCard
                    nodeId="qdrant"
                    title="Tool 2: RAG"
                    subtitle="Qdrant Hybrid (Dense + BM25)"
                    icon={<BookOpen className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    onSelect={handleSelectNode}
                    compact
                  />
                  <FlowNodeCard
                    nodeId="chart"
                    title="Tool 3: Chart"
                    subtitle="JSON spec untuk Recharts"
                    icon={<BarChart3 className="h-3.5 w-3.5" aria-hidden="true" />}
                    activeNode={currentStep.activeNode}
                    secondaryNode={currentStep.secondaryNode}
                    visitedNodes={visitedNodes}
                    onSelect={handleSelectNode}
                    compact
                  />
                </div>
              </div>

              <FlowConnector
                active={currentStep.id === 9}
                label="Stream token + chart + sql + citation"
              />

              {/* 4. Final Response UI */}
              <FlowNodeCard
                nodeId="response"
                title="4. Jawaban Berbukti di Layar User"
                subtitle="Markdown + grafik Recharts + popover sitasi [1][2] + jejak SQL"
                icon={<ShieldCheck className="h-4 w-4" aria-hidden="true" />}
                activeNode={currentStep.activeNode}
                secondaryNode={currentStep.secondaryNode}
                visitedNodes={visitedNodes}
                onSelect={handleSelectNode}
              />
            </div>
          </section>

          {/* RIGHT: Live Step Inspector Panel */}
          <section
            key={currentStep.id}
            aria-label="Detail Transformasi Data Langkah Aktif"
            className="tab-panel-enter flex flex-col gap-4 rounded-xl border border-border bg-card p-5 shadow-[0_1px_3px_rgba(15,23,42,0.04)]"
          >
            {/* Header & Route */}
            <div className="border-b border-border pb-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="inline-flex items-center rounded-full bg-primary/10 px-2.5 py-0.5 text-xs font-semibold text-primary">
                  {currentStep.phase}
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-md border border-border bg-muted/60 px-2 py-1 font-mono text-[11px] text-muted-foreground">
                  <FileCode2 className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                  {currentStep.modulePath}
                </span>
              </div>

              <h1 className="mt-2.5 text-lg font-semibold tracking-tight text-foreground">
                {currentStep.title}
              </h1>

              {/* Data movement pill */}
              <div className="mt-3 flex flex-wrap items-center gap-2 rounded-lg border border-border bg-muted/40 px-3 py-2 text-xs">
                <span className="font-semibold text-muted-foreground">
                  Perpindahan:
                </span>
                <span className="rounded bg-card px-2 py-0.5 font-medium text-foreground ring-1 ring-border">
                  {currentStep.fromLabel}
                </span>
                <ArrowRight
                  className="h-3.5 w-3.5 shrink-0 text-primary"
                  aria-hidden="true"
                />
                <span className="rounded bg-primary/10 px-2 py-0.5 font-semibold text-primary ring-1 ring-primary/20">
                  {currentStep.toLabel}
                </span>
              </div>
            </div>

            {/* Data Transformation: Input -> Output */}
            <div className="space-y-3">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                Data Diproses Menjadi Apa?
              </h2>

              <div className="rounded-xl border border-border bg-muted/30 p-3.5">
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                    Masuk (Input) — {currentStep.inputLabel}
                  </span>
                </div>
                <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-lg border border-border/80 bg-card p-3 font-mono text-xs leading-relaxed text-foreground">
                  {currentStep.inputPayload}
                </pre>
              </div>

              <div className="flex justify-center">
                <span className="inline-flex items-center gap-1 rounded-full bg-primary/10 px-2.5 py-0.5 text-[11px] font-medium text-primary">
                  <ArrowDown className="h-3 w-3" aria-hidden="true" />
                  Berubah menjadi
                </span>
              </div>

              <div className="rounded-xl border border-primary/25 bg-primary/[0.03] p-3.5">
                <div className="mb-1.5 flex items-center justify-between">
                  <span className="text-[11px] font-semibold uppercase tracking-wide text-primary">
                    Keluar (Output) — {currentStep.outputLabel}
                  </span>
                </div>
                <pre className="overflow-x-auto whitespace-pre-wrap break-words rounded-lg border border-primary/20 bg-card p-3 font-mono text-xs leading-relaxed text-foreground">
                  {currentStep.outputPayload}
                </pre>
              </div>
            </div>

            {/* Purpose Explanation */}
            <div className="space-y-2 rounded-xl border border-border bg-background p-4">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-foreground">
                Gunanya Proses Ini Apa?
              </h2>
              <p className="text-sm leading-relaxed text-muted-foreground">
                {currentStep.purpose}
              </p>
            </div>

            {/* Guardrail / Interview Highlight */}
            <div className="rounded-xl border border-emerald-200 bg-emerald-50/70 p-4">
              <div className="flex items-start gap-2.5">
                <ShieldCheck
                  className="mt-0.5 h-4 w-4 shrink-0 text-emerald-700"
                  aria-hidden="true"
                />
                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-emerald-900">
                    Poin Penting / Guardrail untuk Presentasi
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-emerald-900/90">
                    {currentStep.guardrailNote}
                  </p>
                </div>
              </div>
            </div>

            {/* Bottom Prev / Next Footer for easy clicking without scrolling up */}
            <div className="mt-auto flex items-center justify-between border-t border-border pt-3">
              <Button
                type="button"
                variant="outline"
                size="sm"
                onClick={handlePrev}
                disabled={stepIndex === 0}
                className="h-8 gap-1 px-3 text-xs"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Langkah Sebelumnya</span>
              </Button>
              <Button
                type="button"
                size="sm"
                onClick={handleNext}
                disabled={stepIndex === totalSteps - 1}
                className="h-8 gap-1 px-3.5 text-xs"
              >
                <span>
                  {stepIndex === totalSteps - 1
                    ? "Selesai"
                    : "Langkah Berikutnya"}
                </span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
