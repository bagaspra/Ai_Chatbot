import type {
  ChatMessage,
  HealthResponse,
  LlmProvider,
  SourcesListResponse,
  SseFrame,
  ThreadHistoryResponse,
  ThreadListResponse,
  ThreadSummaryItem,
  UploadSourceResponse,
} from "./api-types";
import { createSseParser } from "./sse-parser.mjs";
import { resolveApiBaseUrl } from "./workspace-meta.mjs";

export function getApiBaseUrl(): string {
  return resolveApiBaseUrl(process.env.NEXT_PUBLIC_API_BASE_URL);
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthResponse | null> {
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/health`, {
      method: "GET",
      signal,
      cache: "no-store",
    });
    if (!res.ok) {
      return null;
    }
    return (await res.json()) as HealthResponse;
  } catch {
    return null;
  }
}

export async function fetchThreads(signal?: AbortSignal): Promise<ThreadSummaryItem[]> {
  try {
    const res = await fetch(`${getApiBaseUrl()}/api/threads`, {
      method: "GET",
      signal,
      cache: "no-store",
    });
    if (!res.ok) {
      return [];
    }
    const body = (await res.json()) as ThreadListResponse;
    return Array.isArray(body.threads) ? body.threads : [];
  } catch {
    return [];
  }
}

export async function fetchSources(signal?: AbortSignal): Promise<SourcesListResponse> {
  const res = await fetch(`${getApiBaseUrl()}/api/sources`, {
    method: "GET",
    signal,
    cache: "no-store",
  });
  if (!res.ok) {
    throw new Error(`Gagal memuat daftar sumber pengetahuan (HTTP ${res.status}).`);
  }
  return (await res.json()) as SourcesListResponse;
}

export async function uploadSourceFile(file: File): Promise<UploadSourceResponse> {
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${getApiBaseUrl()}/api/sources/upload`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    let detail = `Gagal mengunggah file (HTTP ${res.status}).`;
    try {
      const errBody = (await res.json()) as { detail?: string };
      if (typeof errBody.detail === "string" && errBody.detail.trim()) {
        detail = errBody.detail;
      }
    } catch {
      // Fallback to HTTP status text
    }
    throw new Error(detail);
  }

  return (await res.json()) as UploadSourceResponse;
}

export async function fetchThreadMessages(
  threadId: string,
  signal?: AbortSignal,
): Promise<ChatMessage[]> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/threads/${encodeURIComponent(threadId)}`,
    {
      method: "GET",
      signal,
      cache: "no-store",
    },
  );
  if (!res.ok) {
    throw new Error(`Gagal memuat riwayat percakapan (HTTP ${res.status}).`);
  }
  const body = (await res.json()) as ThreadHistoryResponse;
  return body.messages.map((item, idx) => ({
    id: `${threadId}-msg-${idx}`,
    role: item.role,
    content: item.content,
    status: "done",
    activeStep: null,
    steps: [],
    sqlTraces: item.sql_traces ?? [],
    docCitations: item.doc_citations ?? [],
    charts: item.charts ?? [],
    turnMs: null,
    error: null,
  }));
}

export async function deleteThread(threadId: string): Promise<void> {
  const res = await fetch(
    `${getApiBaseUrl()}/api/threads/${encodeURIComponent(threadId)}`,
    {
      method: "DELETE",
    },
  );
  if (!res.ok) {
    throw new Error(`Gagal menghapus percakapan (HTTP ${res.status}).`);
  }
}

export interface StreamChatParams {
  message: string;
  threadId: string | null;
  provider?: LlmProvider;
  onFrame: (frame: SseFrame) => void;
  signal?: AbortSignal;
}

export async function streamChatTurn({
  message,
  threadId,
  provider,
  onFrame,
  signal,
}: StreamChatParams): Promise<void> {
  const res = await fetch(`${getApiBaseUrl()}/api/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({
      message,
      thread_id: threadId,
      ...(provider ? { provider } : {}),
    }),
    signal,
  });

  if (!res.ok) {
    let detail = `Permintaan gagal dengan status HTTP ${res.status}.`;
    try {
      const errJson = (await res.json()) as { detail?: string };
      if (typeof errJson.detail === "string") {
        detail = errJson.detail;
      }
    } catch {
      // Keep fallback status message
    }
    throw new Error(detail);
  }

  if (!res.body) {
    throw new Error("Stream respons kosong dari server.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  const parser = createSseParser(onFrame);

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }
      if (value) {
        parser.feed(decoder.decode(value, { stream: true }));
      }
    }
    parser.feed(decoder.decode());
    parser.flush();
  } finally {
    reader.releaseLock();
  }
}
