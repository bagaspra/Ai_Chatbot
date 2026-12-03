"use client";

import { ArrowUpRight } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { QUESTION_CATEGORIES } from "@/lib/workspace-meta.mjs";
import { cn } from "@/lib/utils";

interface StarterPromptsProps {
  onSelectPrompt: (prompt: string) => void;
  disabled?: boolean;
}

export function StarterPrompts({ onSelectPrompt, disabled = false }: StarterPromptsProps) {
  return (
    <section aria-labelledby="starter-prompts-heading" className="space-y-5">
      <div className="space-y-2">
        <h1
          id="starter-prompts-heading"
          className="workspace-hero-title font-bold tracking-tight text-foreground"
        >
          AI-Powered Data Analytics Chatbot
        </h1>
        <p className="max-w-[68ch] text-sm leading-relaxed text-muted-foreground">
          Tanyakan apa saja tentang data transaksi dan prosedur kerja dengan bahasa
          sehari-hari. Anda bisa melihat angka, membandingkan periode, mencari penyebab
          masalah, hingga menelusuri dokumen sumbernya. Pilih contoh pertanyaan di bawah
          atau ketik pertanyaan Anda sendiri.
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-2">
        {QUESTION_CATEGORIES.map((item, idx) => {
          const isFullWidth =
            QUESTION_CATEGORIES.length % 2 === 1 &&
            idx === QUESTION_CATEGORIES.length - 1;
          return (
            <button
              key={item.code}
              type="button"
              disabled={disabled}
              onClick={() => onSelectPrompt(item.sample)}
              className={cn(
                "group flex flex-col justify-between gap-2.5 rounded-xl border border-border bg-card p-4 text-left shadow-[0_1px_2px_rgba(15,23,42,0.04)] transition-[border-color,background-color,box-shadow,transform] duration-150 ease-out hover:border-primary/45 hover:bg-primary/[0.02] hover:shadow-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring active:scale-[0.99] disabled:pointer-events-none disabled:opacity-50",
                isFullWidth && "sm:col-span-2",
              )}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge
                    variant="secondary"
                    className="h-5 min-w-5 justify-center rounded-md px-1.5 font-semibold text-foreground"
                  >
                    {item.code}
                  </Badge>
                  <span className="text-[13px] font-semibold tracking-tight text-foreground">
                    {item.title}
                  </span>
                </div>
                <ArrowUpRight
                  className="h-4 w-4 shrink-0 text-muted-foreground transition-transform duration-150 group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-primary"
                  aria-hidden="true"
                />
              </div>
              <p className="text-xs leading-relaxed text-muted-foreground">
                &ldquo;{item.sample}&rdquo;
              </p>
            </button>
          );
        })}
      </div>
    </section>
  );
}
