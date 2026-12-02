"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bot,
  Clock,
  Database,
  FileSearch,
  FolderOpen,
  Loader2,
  Menu,
  User,
} from "lucide-react";
import { AnalyticsChart } from "@/components/charts/analytics-chart";
import { ChatComposer } from "@/components/chat/chat-composer";
import { MarkdownContent } from "@/components/chat/markdown-content";
import { StarterPrompts } from "@/components/chat/starter-prompts";
import {
  MobileHistoryDrawer,
  ThreadListContent,
} from "@/components/chat/thread-sidebar";
import { EvidenceTrace } from "@/components/evidence/evidence-trace";
import { DataExplorerDialog } from "@/components/sources/data-explorer-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  deleteThread,
  fetchHealth,
  fetchThreadMessages,
  fetchThreads,
  streamChatTurn,
} from "@/lib/api-client";
import type {
  ChatMessage,
  HealthResponse,
  LlmProvider,
  ThreadSummaryItem,
} from "@/lib/api-types";
import {
  applySseEventToAssistant,
  createPendingAssistantMessage,
} from "@/lib/sse-parser.mjs";

export function ChatWorkspace() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [activeThreadId, setActiveThreadId] = useState<string | null>(null);
  const [threads, setThreads] = useState<ThreadSummaryItem[]>([]);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [inputValue, setInputValue] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [isLoadingThread, setIsLoadingThread] = useState(false);
  const [deletingThreadId, setDeletingThreadId] = useState<string | null>(null);
  const [bannerError, setBannerError] = useState<string | null>(null);
  const [mobileDrawerOpen, setMobileDrawerOpen] = useState(false);
  const [explorerOpen, setExplorerOpen] = useState(false);
  const [selectedProvider, setSelectedProvider] = useState<LlmProvider>("openrouter");

  const abortRef = useRef<AbortController | null>(null);
  const endOfChatRef = useRef<HTMLDivElement | null>(null);

  const refreshSidebarThreads = useCallback(async () => {
    const list = await fetchThreads();
    setThreads(list);
  }, []);

  useEffect(() => {
    const ctrl = new AbortController();
    void fetchHealth(ctrl.signal).then((data) => {
      setHealth(data);
      if (data) {
        if (data.openrouter_configured) {
          setSelectedProvider("openrouter");
        } else if (data.llm_configured) {
          setSelectedProvider("deepseek");
        }
      }
    });
    void fetchThreads(ctrl.signal).then(setThreads);
    return () => ctrl.abort();
  }, []);

  useEffect(() => {
    endOfChatRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages.length, isStreaming]);

  const handleStopStreaming = useCallback(() => {
    abortRef.current?.abort();
    abortRef.current = null;
    setIsStreaming(false);
    setMessages((prev) =>
      prev.map((m) =>
        m.status === "streaming"
          ? { ...m, status: "done", activeStep: null }
          : m,
      ),
    );
  }, []);

  const handleNewChat = useCallback(() => {
    if (isStreaming) {
      handleStopStreaming();
    }
    setActiveThreadId(null);
    setMessages([]);
    setBannerError(null);
  }, [handleStopStreaming, isStreaming]);

  const handleDeleteThread = useCallback(
    async (threadId: string) => {
      if (isStreaming && threadId === activeThreadId) {
        handleStopStreaming();
      }
      setDeletingThreadId(threadId);
      setBannerError(null);
      try {
        await deleteThread(threadId);
        setThreads((prev) => prev.filter((item) => item.thread_id !== threadId));
        if (threadId === activeThreadId) {
          setActiveThreadId(null);
          setMessages([]);
        }
      } catch (err) {
        setBannerError(
          err instanceof Error
            ? err.message
            : "Gagal menghapus percakapan.",
        );
      } finally {
        setDeletingThreadId(null);
      }
    },
    [activeThreadId, handleStopStreaming, isStreaming],
  );

  const handleSelectThread = useCallback(
    async (threadId: string) => {
      if (isStreaming) {
        handleStopStreaming();
      }
      setIsLoadingThread(true);
      setBannerError(null);
      try {
        const loaded = await fetchThreadMessages(threadId);
        setActiveThreadId(threadId);
        setMessages(loaded);
      } catch (err) {
        setBannerError(
          err instanceof Error
            ? err.message
            : "Gagal memuat riwayat percakapan.",
        );
      } finally {
        setIsLoadingThread(false);
      }
    },
    [handleStopStreaming, isStreaming],
  );

  const handleSendMessage = useCallback(
    async (rawText: string) => {
      const cleaned = rawText.trim();
      if (!cleaned || isStreaming) {
        return;
      }

      setBannerError(null);
      setInputValue("");

      const turnStamp = Date.now();
      const userMsg: ChatMessage = {
        id: `user-${turnStamp}`,
        role: "user",
        content: cleaned,
        status: "done",
        activeStep: null,
        steps: [],
        sqlTraces: [],
        docCitations: [],
        charts: [],
        turnMs: null,
        error: null,
      };
      const assistantId = `assistant-${turnStamp}`;
      const pendingAssistant = createPendingAssistantMessage(assistantId);

      setMessages((prev) => [...prev, userMsg, pendingAssistant]);
      setIsStreaming(true);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await streamChatTurn({
          message: cleaned,
          threadId: activeThreadId,
          provider: selectedProvider,
          signal: controller.signal,
          onFrame: (frame) => {
            if (
              frame.event === "done" &&
              typeof frame.data.thread_id === "string"
            ) {
              setActiveThreadId(frame.data.thread_id);
            }
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? applySseEventToAssistant(m, frame) : m,
              ),
            );
          },
        });
        void refreshSidebarThreads();
      } catch (err) {
        if (controller.signal.aborted) {
          return;
        }
        const messageText =
          err instanceof Error
            ? err.message
            : "Tidak dapat terhubung ke server analitik.";
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? {
                  ...m,
                  status: "error",
                  activeStep: null,
                  error: { code: "NETWORK_ERROR", message: messageText },
                }
              : m,
          ),
        );
      } finally {
        if (abortRef.current === controller) {
          abortRef.current = null;
        }
        setIsStreaming(false);
      }
    },
    [activeThreadId, isStreaming, refreshSidebarThreads, selectedProvider],
  );

  return (
    <div className="flex min-h-dvh flex-col bg-background text-foreground">
      <header className="sticky top-0 z-20 border-b border-border bg-card/95 backdrop-blur-sm">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2.5 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <Button
              type="button"
              variant="outline"
              size="sm"
              aria-label="Buka riwayat percakapan"
              aria-expanded={mobileDrawerOpen}
              onClick={() => setMobileDrawerOpen(true)}
              className="h-8 w-8 p-0 lg:hidden"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </Button>
            <div className="flex h-7 w-7 items-center justify-center rounded-lg bg-primary text-primary-foreground shadow-sm">
              <BarChart3 className="h-4 w-4" aria-hidden="true" />
            </div>
            <span className="text-sm font-semibold tracking-tight text-foreground sm:text-[15px]">
              Neural Operational Analytics
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="hidden items-center gap-1.5 rounded-md bg-muted/70 px-2.5 py-1 text-[11px] font-medium text-muted-foreground sm:inline-flex">
              <Database className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              DuckDB Read-Only
            </span>
            <span className="hidden items-center gap-1.5 rounded-md bg-muted/70 px-2.5 py-1 text-[11px] font-medium text-muted-foreground md:inline-flex">
              <FileSearch className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              Hybrid Dense + BM25
            </span>
            <Badge
              variant={health ? "secondary" : "outline"}
              className="gap-1.5 border-border/80 bg-muted/70 px-2.5 py-1 text-[11px] font-medium text-foreground"
            >
              <Activity
                className={
                  health
                    ? "h-3.5 w-3.5 text-emerald-600"
                    : "h-3.5 w-3.5 text-muted-foreground"
                }
                aria-hidden="true"
              />
              {health
                ? health.llm_configured
                  ? `${health.llm_model} aktif`
                  : "API terhubung (LLM key belum diisi)"
                : "Backend belum terhubung"}
            </Badge>
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => setExplorerOpen(true)}
              className="h-7 gap-1.5 border-border bg-card px-2.5 text-xs font-medium shadow-[0_1px_2px_rgba(15,23,42,0.04)] hover:bg-accent"
            >
              <FolderOpen className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
              <span>Data &amp; Dokumen</span>
            </Button>
          </div>
        </div>
      </header>

      <DataExplorerDialog
        isOpen={explorerOpen}
        onOpenChange={setExplorerOpen}
      />

      <MobileHistoryDrawer
        isOpen={mobileDrawerOpen}
        onOpenChange={setMobileDrawerOpen}
        threads={threads}
        activeThreadId={activeThreadId}
        isLoadingThread={isLoadingThread}
        deletingThreadId={deletingThreadId}
        onNewChat={handleNewChat}
        onSelectThread={handleSelectThread}
        onDeleteThread={(tid) => void handleDeleteThread(tid)}
      />

      <div className="mx-auto grid w-full max-w-7xl flex-1 gap-6 px-4 pt-5 sm:px-6 lg:grid-cols-[260px_1fr]">
        <aside
          aria-label="Riwayat sesi percakapan"
          className="mb-5 hidden flex-col rounded-xl border border-border bg-card p-3.5 shadow-[0_1px_3px_rgba(15,23,42,0.04)] lg:sticky lg:top-16 lg:flex lg:max-h-[calc(100dvh-5.25rem)]"
        >
          <ThreadListContent
            threads={threads}
            activeThreadId={activeThreadId}
            isLoadingThread={isLoadingThread}
            deletingThreadId={deletingThreadId}
            onNewChat={handleNewChat}
            onSelectThread={handleSelectThread}
            onDeleteThread={(tid) => void handleDeleteThread(tid)}
          />
        </aside>

        <main className="flex min-w-0 flex-col justify-between gap-4">
          {bannerError && (
            <div
              role="alert"
              className="flex items-center gap-2 rounded-lg border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700"
            >
              <AlertTriangle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{bannerError}</span>
            </div>
          )}

          {messages.length === 0 ? (
            <div key={activeThreadId ?? "new-chat"} className="chat-view-enter py-2">
              <StarterPrompts
                onSelectPrompt={(prompt) => void handleSendMessage(prompt)}
                disabled={isStreaming || isLoadingThread}
              />
            </div>
          ) : (
            <div
              key={activeThreadId ?? "active-chat"}
              aria-live="polite"
              aria-busy={isStreaming}
              className="chat-view-enter flex-1 space-y-5 py-1"
            >
              {messages.map((msg) =>
                msg.role === "user" ? (
                  <article
                    key={msg.id}
                    className="chat-msg-enter ml-auto flex max-w-2xl items-start justify-end gap-2.5"
                  >
                    <div className="rounded-2xl rounded-tr-sm bg-primary px-4 py-2.5 text-sm text-primary-foreground shadow-sm">
                      <p className="whitespace-pre-wrap">{msg.content}</p>
                    </div>
                    <span
                      aria-hidden="true"
                      className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-border bg-card text-muted-foreground"
                    >
                      <User className="h-4 w-4" />
                    </span>
                  </article>
                ) : (
                  <article
                    key={msg.id}
                    className="chat-msg-enter flex items-start gap-3"
                  >
                    <span
                      aria-hidden="true"
                      className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary/10 text-primary"
                    >
                      <Bot className="h-4 w-4" />
                    </span>

                    <div className="min-w-0 flex-1 rounded-2xl rounded-tl-sm border border-border bg-card p-4 shadow-[0_1px_3px_rgba(15,23,42,0.04)]">
                      {msg.status === "streaming" && msg.activeStep && (
                        <div
                          key={msg.activeStep}
                          className="chat-step-enter mb-2.5 inline-flex items-center gap-2 rounded-full border border-primary/20 bg-primary/10 px-3 py-1 text-xs font-medium text-primary"
                        >
                          <Loader2
                            className="h-3.5 w-3.5 animate-spin"
                            aria-hidden="true"
                          />
                          <span>{msg.activeStep}</span>
                        </div>
                      )}

                      {msg.content ? (
                        <MarkdownContent content={msg.content} />
                      ) : msg.status === "streaming" ? (
                        <p className="text-xs italic text-muted-foreground">
                          Menunggu sintesis jawaban dari bukti analitik...
                        </p>
                      ) : null}

                      {msg.error && (
                        <div
                          role="alert"
                          className="mt-2.5 flex items-start gap-2 rounded-lg border border-red-200 bg-red-50 p-3 text-xs text-red-700"
                        >
                          <AlertTriangle
                            className="mt-0.5 h-4 w-4 shrink-0"
                            aria-hidden="true"
                          />
                          <div>
                            <p className="font-semibold">{msg.error.code}</p>
                            <p>{msg.error.message}</p>
                          </div>
                        </div>
                      )}

                      {msg.charts.map((chartSpec, cIdx) => (
                        <AnalyticsChart
                          key={`${msg.id}-chart-${cIdx}`}
                          spec={chartSpec}
                        />
                      ))}

                      <EvidenceTrace
                        sqlTraces={msg.sqlTraces}
                        docCitations={msg.docCitations}
                      />

                      {msg.turnMs !== null && msg.turnMs !== undefined && (
                        <div className="mt-2.5 flex items-center gap-1 text-[11px] tabular-nums text-muted-foreground">
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          <span>Selesai dalam {(msg.turnMs / 1000).toFixed(2)} dtk</span>
                        </div>
                      )}
                    </div>
                  </article>
                ),
              )}
              <div ref={endOfChatRef} />
            </div>
          )}

          <div className="sticky bottom-0 z-10 bg-gradient-to-t from-background via-background/95 to-background/0 pb-4 pt-3">
            <ChatComposer
              value={inputValue}
              onChange={setInputValue}
              onSubmit={(text) => void handleSendMessage(text)}
              onStop={handleStopStreaming}
              isStreaming={isStreaming}
              provider={selectedProvider}
              onProviderChange={setSelectedProvider}
              openrouterReady={Boolean(health?.openrouter_configured)}
              deepseekReady={Boolean(health?.llm_configured)}
            />
          </div>
        </main>
      </div>
    </div>
  );
}
