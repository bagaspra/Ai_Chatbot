"use client";

import { useCallback, useEffect, useId, useRef } from "react";
import { History, MessageSquarePlus, MessagesSquare, Trash2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ThreadSummaryItem } from "@/lib/api-types";
import { cn } from "@/lib/utils";

interface ThreadListPanelProps {
  threads: ThreadSummaryItem[];
  activeThreadId: string | null;
  isLoadingThread: boolean;
  deletingThreadId: string | null;
  onNewChat: () => void;
  onSelectThread: (threadId: string) => void;
  onDeleteThread: (threadId: string) => void;
}

export function ThreadListContent({
  threads,
  activeThreadId,
  isLoadingThread,
  deletingThreadId,
  onNewChat,
  onSelectThread,
  onDeleteThread,
}: ThreadListPanelProps) {
  return (
    <div className="flex h-full flex-col gap-3">
      <Button
        type="button"
        onClick={onNewChat}
        className="w-full justify-start gap-2 text-xs font-semibold"
        size="sm"
      >
        <MessageSquarePlus className="h-4 w-4" aria-hidden="true" />
        Percakapan Baru
      </Button>

      <div className="flex items-center gap-1.5 px-1 pt-1 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
        <History className="h-3.5 w-3.5" aria-hidden="true" />
        <span>Riwayat Sesi ({threads.length})</span>
      </div>

      {threads.length === 0 ? (
        <p className="rounded-lg border border-dashed border-border bg-muted/40 p-3 text-xs leading-relaxed text-muted-foreground">
          Belum ada riwayat percakapan tersimpan. Mulai tanyakan data atau SOP untuk
          membuat sesi baru.
        </p>
      ) : (
        <ul className="flex-1 space-y-1 overflow-y-auto pr-1">
          {threads.map((item) => {
            const isActive = item.thread_id === activeThreadId;
            const isDeleting = item.thread_id === deletingThreadId;
            return (
              <li key={item.thread_id}>
                <div
                  className={cn(
                    "group flex items-center gap-1 rounded-lg border pr-1 transition-colors duration-150",
                    isActive
                      ? "border-primary/20 bg-primary/10 text-primary"
                      : "border-transparent text-muted-foreground hover:bg-accent hover:text-foreground",
                    isDeleting && "pointer-events-none opacity-50",
                  )}
                >
                  <button
                    type="button"
                    disabled={isLoadingThread || isDeleting}
                    onClick={() => onSelectThread(item.thread_id)}
                    className={cn(
                      "flex min-w-0 flex-1 items-start gap-2 rounded-lg px-2.5 py-2 text-left text-xs focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      isActive && "font-semibold",
                    )}
                  >
                    <MessagesSquare
                      className="mt-0.5 h-3.5 w-3.5 shrink-0"
                      aria-hidden="true"
                    />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate">{item.title}</span>
                      <span className="text-[10px] tabular-nums opacity-75">
                        {item.message_count} pesan
                      </span>
                    </span>
                  </button>

                  <button
                    type="button"
                    disabled={isLoadingThread || isDeleting}
                    aria-label={`Hapus percakapan ${item.title}`}
                    title="Hapus percakapan"
                    onClick={() => onDeleteThread(item.thread_id)}
                    className="flex h-7 w-7 shrink-0 items-center justify-center rounded-md text-muted-foreground opacity-70 transition-[opacity,color,background-color,transform] duration-150 hover:bg-red-500/10 hover:text-red-600 focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring active:scale-95 sm:opacity-0 sm:group-hover:opacity-100 sm:group-focus-within:opacity-100"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}

interface MobileHistoryDrawerProps extends ThreadListPanelProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
}

export function MobileHistoryDrawer({
  isOpen,
  onOpenChange,
  threads,
  activeThreadId,
  isLoadingThread,
  deletingThreadId,
  onNewChat,
  onSelectThread,
  onDeleteThread,
}: MobileHistoryDrawerProps) {
  const dialogId = useId();
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const scrollerRef = useRef<HTMLDivElement | null>(null);
  const sheetRef = useRef<HTMLElement | null>(null);

  const closeDrawer = useCallback(() => {
    const scroller = scrollerRef.current;
    if (!scroller) {
      return;
    }
    scroller.scrollTo({ left: scroller.offsetWidth, behavior: "auto" });
  }, []);

  useEffect(() => {
    const dialog = dialogRef.current;
    const scroller = scrollerRef.current;
    const sheet = sheetRef.current;
    if (!dialog || !scroller || !sheet || typeof window === "undefined") {
      return;
    }

    const visibleThreshold = Math.min(0.05, 1 / Math.max(window.innerWidth, 1));
    const observer = new IntersectionObserver(
      (entries) => {
        const latest = entries[entries.length - 1];
        if (!latest || !dialog.open) {
          return;
        }
        if (latest.intersectionRatio < visibleThreshold) {
          dialog.close();
          onOpenChange(false);
        }
      },
      { root: dialog, threshold: [visibleThreshold, 1] },
    );
    observer.observe(sheet);

    let detachScrollFallback: (() => void) | undefined;
    if (typeof CSS !== "undefined" && !CSS.supports("animation-timeline: scroll()")) {
      const handleScroll = () => {
        if (sheet.offsetWidth > 0) {
          const ratio = Math.max(
            0,
            Math.min(1, 1 - scroller.scrollLeft / sheet.offsetWidth),
          );
          dialog.style.setProperty("--drawer-backdrop", String(ratio));
        }
      };
      scroller.addEventListener("scroll", handleScroll, { passive: true });
      detachScrollFallback = () => scroller.removeEventListener("scroll", handleScroll);
    }

    return () => {
      observer.disconnect();
      detachScrollFallback?.();
    };
  }, [onOpenChange]);

  useEffect(() => {
    const dialog = dialogRef.current;
    const scroller = scrollerRef.current;
    if (!dialog || !scroller || typeof window === "undefined") {
      return;
    }

    let cancelled = false;

    async function runOpen() {
      if (!dialog || !scroller || dialog.open) {
        return;
      }
      dialog.showModal();
      if (
        typeof CSS !== "undefined" &&
        !CSS.supports("scroll-initial-target", "nearest")
      ) {
        scroller.scrollTo({ left: scroller.offsetWidth, behavior: "instant" as ScrollBehavior });
        await new Promise<void>((resolve) => {
          requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
        });
      }
      if (!cancelled) {
        scroller.scrollTo({ left: 0, behavior: "auto" });
      }
    }

    if (isOpen) {
      void runOpen();
    } else if (dialog.open) {
      closeDrawer();
    }

    return () => {
      cancelled = true;
    };
  }, [isOpen, closeDrawer]);

  return (
    <dialog
      id={dialogId}
      ref={dialogRef}
      className="Drawer lg:hidden"
      aria-label="Riwayat percakapan"
      onClick={(e) => {
        if (sheetRef.current && !sheetRef.current.contains(e.target as Node)) {
          closeDrawer();
        }
      }}
      onCancel={(e) => {
        if (e.cancelable) {
          e.preventDefault();
          closeDrawer();
        } else {
          onOpenChange(false);
        }
      }}
    >
      <div ref={scrollerRef} className="Drawer-scroller">
        <nav ref={sheetRef} className="Drawer-sheet p-4">
          <div className="mb-3 flex items-center justify-between border-b border-border pb-2.5">
            <span className="text-sm font-semibold">Sesi Percakapan</span>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              autoFocus
              aria-label="Tutup menu riwayat"
              onClick={closeDrawer}
              className="h-7 w-7 p-0"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </Button>
          </div>

          <ThreadListContent
            threads={threads}
            activeThreadId={activeThreadId}
            isLoadingThread={isLoadingThread}
            deletingThreadId={deletingThreadId}
            onNewChat={() => {
              onNewChat();
              closeDrawer();
            }}
            onSelectThread={(tid) => {
              onSelectThread(tid);
              closeDrawer();
            }}
            onDeleteThread={onDeleteThread}
          />
        </nav>
      </div>
    </dialog>
  );
}
