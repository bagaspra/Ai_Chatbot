"use client";

import { useId, useRef } from "react";
import { CornerDownLeft, Square } from "lucide-react";
import { Button } from "@/components/ui/button";

interface ChatComposerProps {
  value: string;
  onChange: (next: string) => void;
  onSubmit: (message: string) => void;
  onStop: () => void;
  isStreaming: boolean;
}

export function ChatComposer({
  value,
  onChange,
  onSubmit,
  onStop,
  isStreaming,
}: ChatComposerProps) {
  const textareaId = useId();
  const formRef = useRef<HTMLFormElement | null>(null);
  const lastCompositionEndAtRef = useRef<number | null>(null);

  function handleFormSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const cleaned = value.trim();
    if (!cleaned || isStreaming) {
      return;
    }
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
      className="rounded-xl border border-border bg-card p-3 shadow-sm focus-within:border-primary/60 focus-within:ring-1 focus-within:ring-ring"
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

      <div className="mt-2 flex flex-wrap items-center justify-between gap-2 border-t border-border/60 pt-2">
        <span className="text-[11px] text-muted-foreground">
          Tekan <kbd className="rounded bg-muted px-1.5 py-0.5 font-mono text-[10px]">Enter</kbd> untuk
          kirim, <kbd className="rounded bg-muted px-1.5 py-0.5 font-mono text-[10px]">Shift+Enter</kbd>{" "}
          untuk baris baru
        </span>

        <div className="flex items-center gap-2">
          {isStreaming ? (
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={onStop}
              className="gap-1.5 text-xs"
            >
              <Square className="h-3.5 w-3.5 fill-current" aria-hidden="true" />
              Hentikan
            </Button>
          ) : (
            <Button
              type="submit"
              size="sm"
              disabled={value.trim().length === 0}
              className="gap-1.5 text-xs"
            >
              <span>Kirim</span>
              <CornerDownLeft className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          )}
        </div>
      </div>
    </form>
  );
}
