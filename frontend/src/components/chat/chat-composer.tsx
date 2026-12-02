"use client";

import { useId, useRef, useState } from "react";
import { CornerDownLeft, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { LlmProvider } from "@/lib/api-types";

interface ChatComposerProps {
  value: string;
  onChange: (next: string) => void;
  onSubmit: (message: string) => void;
  onStop: () => void;
  isStreaming: boolean;
  provider: LlmProvider;
  onProviderChange: (provider: LlmProvider) => void;
  openrouterReady: boolean;
  deepseekReady: boolean;
}

export function ChatComposer({
  value,
  onChange,
  onSubmit,
  onStop,
  isStreaming,
  provider,
  onProviderChange,
  openrouterReady,
  deepseekReady,
}: ChatComposerProps) {
  const textareaId = useId();
  const modelSelectId = useId();
  const formRef = useRef<HTMLFormElement | null>(null);
  const lastCompositionEndAtRef = useRef<number | null>(null);
  const [justSubmitted, setJustSubmitted] = useState(false);

  function handleFormSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = value.trim();
    if (!cleaned || isStreaming) {
      return;
    }
    setJustSubmitted(true);
    setTimeout(() => setJustSubmitted(false), 220);
    onSubmit(cleaned);
  }

  function handleKeyDown(event: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();

      const nativeEvt = event.nativeEvent;
      if (nativeEvt.isComposing || nativeEvt.keyCode === 229) {
        return;
      }

      if (
        lastCompositionEndAtRef.current !== null &&
        Math.abs(nativeEvt.timeStamp - lastCompositionEndAtRef.current) < 50
      ) {
        return;
      }

      if (!isStreaming && value.trim().length > 0) {
        formRef.current?.requestSubmit();
      }
    }
  }

  return (
    <form
      ref={formRef}
      onSubmit={handleFormSubmit}
      aria-label="Form pengiriman pertanyaan analitik"
      className={`rounded-xl border bg-card p-3 shadow-[0_2px_10px_-3px_rgba(15,23,42,0.07)] transition-[border-color,box-shadow] duration-150 focus-within:border-primary/60 focus-within:ring-2 focus-within:ring-ring/20 ${
        justSubmitted ? "border-primary ring-2 ring-primary/25" : "border-border"
      }`}
    >
      <label htmlFor={textareaId} className="sr-only">
        Pertanyaan analitik operasional
      </label>
      <textarea
        id={textareaId}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        onCompositionEnd={(e) => {
          lastCompositionEndAtRef.current = e.nativeEvent.timeStamp;
        }}
        onKeyDown={handleKeyDown}
        placeholder="Tanyakan metrik transaksi, tren bulanan, penyebab gagal, atau prosedur SOP..."
        rows={2}
        className="chat-autogrow-textarea resize-none border-0 bg-transparent px-1 py-1 text-sm text-foreground placeholder:text-muted-foreground focus:outline-none"
      />

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-border/70 pt-2">
        <div className="flex flex-wrap items-center gap-2.5">
          <label htmlFor={modelSelectId} className="sr-only">
            Pilih penyedia model AI
          </label>
          <select
            id={modelSelectId}
            name="llm_provider"
            value={provider}
            disabled={isStreaming}
            onChange={(e) => onProviderChange(e.target.value as LlmProvider)}
            className="model-select focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:opacity-60"
          >
            <option value="openrouter" disabled={!openrouterReady}>
              OpenRouter{openrouterReady ? "" : " (belum diatur)"}
            </option>
            <option value="deepseek" disabled={!deepseekReady}>
              DeepSeek{deepseekReady ? "" : " (belum diatur)"}
            </option>
          </select>

          <span className="hidden text-[11px] text-muted-foreground md:inline">
            <kbd className="rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-foreground">
              Enter
            </kbd>{" "}
            kirim,{" "}
            <kbd className="rounded border border-border bg-muted px-1.5 py-0.5 font-mono text-[10px] text-foreground">
              Shift+Enter
            </kbd>{" "}
            baris baru
          </span>
        </div>

        <div className="ml-auto flex items-center gap-2">
          {isStreaming ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onStop}
              className="gap-1.5 text-xs transition-transform duration-150 ease-out active:scale-[0.96]"
            >
              <Square className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
              Hentikan
            </Button>
          ) : (
            <Button
              type="submit"
              size="sm"
              disabled={value.trim().length === 0}
              className="group gap-1.5 text-xs transition-transform duration-150 ease-out active:scale-[0.96]"
            >
              <span>Kirim</span>
              <CornerDownLeft
                className="h-3.5 w-3.5 transition-transform duration-150 ease-out group-hover:-translate-x-0.5"
                aria-hidden="true"
              />
            </Button>
          )}
        </div>
      </div>
    </form>
  );
}
