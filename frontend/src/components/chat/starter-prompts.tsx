"use client";

import { ArrowUpRight } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { QUESTION_CATEGORIES } from "@/lib/workspace-meta.mjs";

interface StarterPromptsProps {
  onSelectPrompt: (prompt: string) => void;
  disabled?: boolean;
}

export function StarterPrompts({ onSelectPrompt, disabled = false }: StarterPromptsProps) {
  return (
    <section aria-labelledby="starter-prompts-heading" className="space-y-4">
      <div className="space-y-1.5">
        <h1
          id="starter-prompts-heading"
          className="workspace-hero-title font-bold tracking-tight text-foreground"
        >
          AI-Powered Data Analytics Chatbot
        </h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          Eksplorasi data transaksi DuckDB, telusuri akar peningkatan kegagalan, dan
          rujuk prosedur SOP bersitasi dalam satu percakapan Bahasa Indonesia. Pilih
          contoh pertanyaan di bawah atau ketik pertanyaan Anda sendiri.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {QUESTION_CATEGORIES.map((item) => (
          <button
            key={item.code}
            type="button"
            disabled={disabled}
            onClick={() => onSelectPrompt(item.sample)}
            className="group flex flex-col justify-between gap-2.5 rounded-xl border border-border bg-card p-4 text-left shadow-sm transition-all hover:border-primary/50 hover:bg-accent/30 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:pointer-events-none disabled:opacity-50"
          >
            <div className="flex w-full items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <Badge variant="secondary" className="font-semibold">
                  {item.code}
                </Badge>
                <span className="text-xs font-semibold tracking-tight text-foreground">
                  {item.title}
                </span>
              </div>
              <ArrowUpRight
                className="h-4 w-4 text-muted-foreground transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary"
                aria-hidden="true"
              />
            </div>
            <p className="text-xs leading-relaxed text-muted-foreground">
              &ldquo;{item.sample}&rdquo;
            </p>
          </button>
        ))}
      </div>
    </section>
  );
}
