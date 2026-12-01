/**
 * Pure incremental Server-Sent Events (SSE) parser, turn state reducer,
 * and chart payload validator shared by the UI and Node unit tests.
 *
 * @typedef {import("./api-types").SseFrame} SseFrame
 * @typedef {import("./api-types").ChartPayload} ChartPayload
 * @typedef {import("./api-types").ChatMessage} ChatMessage
 */

/** @type {Set<import("./api-types").ChartKind>} */
const VALID_CHART_TYPES = new Set(["bar", "line", "pie"]);

/**
 * Create an incremental SSE frame parser that handles arbitrary chunk boundaries
 * and both LF (\n\n) and CRLF (\r\n\r\n) frame delimiters.
 *
 * @param {(frame: SseFrame) => void} onEvent
 * @returns {{ feed: (chunkText: string) => void, flush: () => void }}
 */
export function createSseParser(onEvent) {
  let buffer = "";

  function processBlock(rawBlock) {
    const trimmed = rawBlock.trim();
    if (!trimmed) {
      return;
    }

    let eventName = "message";
    const dataLines = [];

    for (const rawLine of rawBlock.split(/\r?\n/)) {
      if (!rawLine || rawLine.startsWith(":")) {
        continue;
      }
      const colonIdx = rawLine.indexOf(":");
      if (colonIdx === -1) {
        continue;
      }
      const field = rawLine.slice(0, colonIdx).trim();
      let value = rawLine.slice(colonIdx + 1);
      if (value.startsWith(" ")) {
        value = value.slice(1);
      }

      if (field === "event") {
        eventName = value.trim() || "message";
      } else if (field === "data") {
        dataLines.push(value);
      }
    }

    if (dataLines.length === 0) {
      return;
    }

    const joined = dataLines.join("\n");
    try {
      const parsed = JSON.parse(joined);
      onEvent({ event: eventName, data: parsed });
    } catch {
      onEvent({
        event: "error",
        data: { code: "SSE_PARSE_ERROR", message: "Format payload SSE tidak valid." },
      });
    }
  }

  return {
    feed(chunkText) {
      if (!chunkText) {
        return;
      }
      buffer += chunkText;
      const parts = buffer.split(/\r?\n\r?\n/);
      buffer = parts.pop() ?? "";
      for (const block of parts) {
        processBlock(block);
      }
    },
    flush() {
      if (buffer.trim()) {
        processBlock(buffer);
      }
      buffer = "";
    },
  };
}

/**
 * Validate and normalize a backend chart specification before passing to Recharts.
 *
 * @param {unknown} raw
 * @returns {{ ok: true, chart: ChartPayload } | { ok: false, reason: string }}
 */
export function normalizeChartSpec(raw) {
  if (!raw || typeof raw !== "object") {
    return { ok: false, reason: "Spesifikasi grafik kosong." };
  }

  const candidate = /** @type {Record<string, unknown>} */ (raw);
  const rawType = typeof candidate.chart_type === "string" ? candidate.chart_type.trim() : "";
  if (!VALID_CHART_TYPES.has(/** @type {import("./api-types").ChartKind} */ (rawType))) {
    return { ok: false, reason: `Tipe grafik '${rawType || "unknown"}' tidak didukung.` };
  }
  const chartType = /** @type {import("./api-types").ChartKind} */ (rawType);

  const xKey = typeof candidate.x_key === "string" ? candidate.x_key.trim() : "";
  if (!xKey) {
    return { ok: false, reason: "Kolom sumbu-X (x_key) tidak ditemukan." };
  }

  const rawSeries = Array.isArray(candidate.series) ? candidate.series : [];
  const series = rawSeries
    .filter((item) => item && typeof item.key === "string" && item.key.trim().length > 0)
    .map((item) => ({
      key: String(item.key).trim(),
      label:
        typeof item.label === "string" && item.label.trim().length > 0
          ? item.label.trim()
          : String(item.key).trim(),
    }));

  if (series.length === 0) {
    return { ok: false, reason: "Seri numerik grafik kosong." };
  }

  const rawData = Array.isArray(candidate.data) ? candidate.data : [];
  /** @type {Record<string, unknown>[]} */
  const validRows = rawData.filter((row) => {
    if (!row || typeof row !== "object" || !(xKey in row)) {
      return false;
    }
    return series.every((s) => {
      const val = /** @type {Record<string, unknown>} */ (row)[s.key];
      return typeof val === "number" && Number.isFinite(val);
    });
  });

  if (validRows.length === 0) {
    return { ok: false, reason: "Data grafik tidak memiliki baris numerik yang valid." };
  }

  return {
    ok: true,
    chart: {
      chart_type: chartType,
      title:
        typeof candidate.title === "string" && candidate.title.trim().length > 0
          ? candidate.title.trim()
          : "Visualisasi Data Operasional",
      x_key: xKey,
      series: chartType === "pie" ? [series[0]] : series,
      data: validRows.slice(0, 50),
    },
  };
}

/**
 * Create an empty assistant message state ready to accumulate SSE events.
 *
 * @param {string} id
 * @returns {ChatMessage}
 */
export function createPendingAssistantMessage(id) {
  return {
    id,
    role: "assistant",
    content: "",
    status: "streaming",
    activeStep: "Menghubungkan ke asisten analitik...",
    steps: [],
    sqlTraces: [],
    docCitations: [],
    charts: [],
    turnMs: null,
    error: null,
  };
}

/**
 * Pure reducer applying a single `{ event, data }` SSE frame onto an assistant message.
 *
 * @param {ChatMessage} message
 * @param {SseFrame} frame
 * @returns {ChatMessage}
 */
export function applySseEventToAssistant(message, frame) {
  if (!frame || typeof frame !== "object") {
    return message;
  }
  const { event, data } = frame;
  if (!data || typeof data !== "object") {
    return message;
  }

  switch (event) {
    case "step": {
      const label = typeof data.label === "string" ? data.label : "Memproses...";
      const steps = message.steps.includes(label) ? message.steps : [...message.steps, label];
      return {
        ...message,
        activeStep: label,
        steps,
      };
    }
    case "sql_trace": {
      return {
        ...message,
        sqlTraces: [
          ...message.sqlTraces,
          {
            purpose: String(data.purpose ?? ""),
            sql: String(data.sql ?? ""),
            columns: Array.isArray(data.columns) ? data.columns : [],
            rows: Array.isArray(data.rows) ? data.rows : [],
            row_count: Number(data.row_count ?? 0),
            truncated: Boolean(data.truncated),
            execution_ms: Number(data.execution_ms ?? 0),
            ok: data.ok !== false,
            error: data.error ? String(data.error) : null,
          },
        ],
      };
    }
    case "doc_citation": {
      return {
        ...message,
        docCitations: [
          ...message.docCitations,
          {
            query: String(data.query ?? ""),
            citations: Array.isArray(data.citations) ? data.citations : [],
          },
        ],
      };
    }
    case "chart": {
      return {
        ...message,
        charts: [...message.charts, /** @type {ChartPayload} */ (/** @type {unknown} */ (data))],
      };
    }
    case "token": {
      const delta = typeof data.delta === "string" ? data.delta : "";
      return {
        ...message,
        content: message.content + delta,
      };
    }
    case "done": {
      return {
        ...message,
        status: "done",
        activeStep: null,
        turnMs: typeof data.turn_ms === "number" ? data.turn_ms : null,
      };
    }
    case "error": {
      const errMsg =
        typeof data.message === "string" && data.message.trim()
          ? data.message
          : "Terjadi kendala saat memproses permintaan.";
      return {
        ...message,
        status: "error",
        activeStep: null,
        error: {
          code: String(data.code ?? "AGENT_ERROR"),
          message: errMsg,
        },
      };
    }
    default:
      return message;
  }
}
