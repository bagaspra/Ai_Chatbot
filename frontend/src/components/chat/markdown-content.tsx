"use client";

import { useEffect, useId, useMemo, useRef, useState } from "react";
import { FileText } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { extractInlineCitations } from "@/lib/citation-parser.mjs";

interface CitationMeta {
  index: number;
  raw: string;
  sourceFile: string;
  section: string;
  pageOrPart: string;
}

interface CitationToggletipProps {
  citation: CitationMeta;
}

function CitationToggletip({ citation }: CitationToggletipProps) {
  const popoverId = useId();
  const buttonRef = useRef<HTMLButtonElement | null>(null);
  const popoverRef = useRef<HTMLSpanElement | null>(null);
  const closeTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [isExpanded, setIsExpanded] = useState(false);

  useEffect(() => {
    const popEl = popoverRef.current;
    if (!popEl) {
      return;
    }

    const onToggle = (event: Event) => {
      const toggleEvt = event as ToggleEvent;
      setIsExpanded(toggleEvt.newState === "open");
    };

    // Fallback for browsers where popover="hint" is unsupported (switches to "auto" before open)
    const probe = document.createElement("div");
    probe.popover = "hint";
    const needsAutoFallback = probe.popover !== "hint";

    const onBeforeToggle = (event: Event) => {
      const toggleEvt = event as ToggleEvent;
      if (needsAutoFallback && toggleEvt.newState === "open") {
        popEl.popover = "auto";
      }
    };

    popEl.addEventListener("toggle", onToggle);
    popEl.addEventListener("beforetoggle", onBeforeToggle);
    return () => {
      popEl.removeEventListener("toggle", onToggle);
      popEl.removeEventListener("beforetoggle", onBeforeToggle);
    };
  }, []);

  const clearCloseTimer = () => {
    if (closeTimerRef.current !== null) {
      clearTimeout(closeTimerRef.current);
      closeTimerRef.current = null;
    }
  };

  const openOnHoverFallback = () => {
    clearCloseTimer();
    const popEl = popoverRef.current;
    if (
      popEl &&
      !("interestForElement" in HTMLButtonElement.prototype) &&
      typeof popEl.showPopover === "function" &&
      !popEl.matches(":popover-open")
    ) {
      try {
        popEl.showPopover();
      } catch {
        // Ignore if browser rejects non-user-gesture showPopover
      }
    }
  };

  const scheduleCloseFallback = () => {
    clearCloseTimer();
    const popEl = popoverRef.current;
    if (
      popEl &&
      !("interestForElement" in HTMLButtonElement.prototype) &&
      typeof popEl.hidePopover === "function"
    ) {
      closeTimerRef.current = setTimeout(() => {
        if (popEl.matches(":popover-open")) {
          try {
            popEl.hidePopover();
          } catch {
            // Ignore
          }
        }
      }, 140);
    }
  };

  const triggerProps: Record<string, unknown> = {
    interestfor: popoverId,
  };

  const popoverProps: Record<string, unknown> = {
    popover: "hint",
  };

  return (
    <span className="inline-flex items-baseline align-baseline">
      <button
        ref={buttonRef}
        type="button"
        popoverTarget={popoverId}
        popoverTargetAction="show"
        aria-expanded={isExpanded}
        aria-label={`Lihat sumber ${citation.index}: ${citation.sourceFile}`}
        onMouseEnter={openOnHoverFallback}
        onMouseLeave={scheduleCloseFallback}
        className="mx-0.5 inline-flex h-[18px] min-w-[18px] -translate-y-0.5 items-center justify-center rounded-full border border-border bg-muted/85 px-1.5 font-mono text-[10px] font-semibold text-primary transition-colors hover:border-primary/60 hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        {...triggerProps}
      >
        {citation.index}
      </button>
      <span
        ref={popoverRef}
        id={popoverId}
        role="tooltip"
        onMouseEnter={clearCloseTimer}
        onMouseLeave={scheduleCloseFallback}
        className="citation-popover text-left font-sans font-normal"
        {...popoverProps}
      >
        <span className="flex items-start gap-2">
          <FileText
            className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary"
            aria-hidden="true"
          />
          <span className="space-y-0.5">
            <span className="block font-semibold text-foreground">
              {citation.sourceFile}
            </span>
            {citation.section && (
              <span className="block text-[11px] text-muted-foreground">
                {citation.section}
              </span>
            )}
            {citation.pageOrPart && (
              <span className="inline-block rounded bg-muted px-1.5 py-0.5 text-[10px] font-medium text-foreground">
                {citation.pageOrPart}
              </span>
            )}
          </span>
        </span>
      </span>
    </span>
  );
}

interface MarkdownContentProps {
  content: string;
}

export function MarkdownContent({ content }: MarkdownContentProps) {
  const { formattedMarkdown, citations } = useMemo(
    () => extractInlineCitations(content),
    [content],
  );

  const citationByHref = useMemo(() => {
    const map = new Map<string, CitationMeta>();
    for (const item of citations) {
      map.set(`#sumber-${item.index}`, item);
    }
    return map;
  }, [citations]);

  return (
    <div className="space-y-2.5 text-sm leading-relaxed text-foreground">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p className="leading-relaxed">{children}</p>,
          strong: ({ children }) => (
            <strong className="font-semibold text-foreground">{children}</strong>
          ),
          a: ({ href, children }) => {
            if (href && citationByHref.has(href)) {
              const cit = citationByHref.get(href);
              if (cit) {
                return <CitationToggletip citation={cit} />;
              }
            }
            return (
              <a
                href={href}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-primary underline underline-offset-2"
              >
                {children}
              </a>
            );
          },
          ul: ({ children }) => (
            <ul className="list-disc space-y-1 pl-5">{children}</ul>
          ),
          ol: ({ children }) => (
            <ol className="list-decimal space-y-1 pl-5">{children}</ol>
          ),
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          h1: ({ children }) => (
            <h3 className="pt-1 text-base font-semibold tracking-tight">{children}</h3>
          ),
          h2: ({ children }) => (
            <h3 className="pt-1 text-sm font-semibold tracking-tight">{children}</h3>
          ),
          h3: ({ children }) => (
            <h4 className="pt-1 text-sm font-semibold">{children}</h4>
          ),
          code: ({ className, children }) => {
            const isBlock = Boolean(className);
            if (isBlock) {
              return (
                <code className="block overflow-x-auto rounded-md bg-slate-950 p-3 font-mono text-xs text-slate-100">
                  {children}
                </code>
              );
            }
            return (
              <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground">
                {children}
              </code>
            );
          },
          blockquote: ({ children }) => (
            <blockquote className="border-l-2 border-primary/60 pl-3 italic text-muted-foreground">
              {children}
            </blockquote>
          ),
          table: ({ children }) => (
            <div className="overflow-x-auto rounded-lg border border-border">
              <table className="w-full border-collapse text-left text-xs">
                {children}
              </table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="bg-muted/70 text-foreground">{children}</thead>
          ),
          th: ({ children }) => (
            <th className="border-b border-border px-3 py-2 font-semibold">
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td className="border-b border-border/50 px-3 py-1.5 text-muted-foreground">
              {children}
            </td>
          ),
        }}
      >
        {formattedMarkdown}
      </ReactMarkdown>
    </div>
  );
}
