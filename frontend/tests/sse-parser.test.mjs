import assert from "node:assert/strict";
import test from "node:test";
import {
  applySseEventToAssistant,
  createPendingAssistantMessage,
  createSseParser,
  normalizeChartSpec,
} from "../src/lib/sse-parser.mjs";

test("createSseParser reassembles arbitrary chunk splits, CRLF delimiters, and comments", () => {
  const received = [];
  const parser = createSseParser((frame) => received.push(frame));

  parser.feed(": keep-alive comment\r\n\r\nevent: step\r\ndata: {\"sta");
  parser.feed("tus\":\"running\",\"label\":\"Menjalankan SQL...\"}\r\n\r\n");
  parser.feed("event: token\ndata: {\"delta\":\"Halo \"}\n\nevent: token\ndata: {\"delta\":\"dunia\"}");
  parser.flush();

  assert.equal(received.length, 3);
  assert.deepEqual(received[0], {
    event: "step",
    data: { status: "running", label: "Menjalankan SQL..." },
  });
  assert.deepEqual(received[1], { event: "token", data: { delta: "Halo " } });
  assert.deepEqual(received[2], { event: "token", data: { delta: "dunia" } });
});

test("createSseParser surfaces malformed JSON frames as structured SSE_PARSE_ERROR", () => {
  const received = [];
  const parser = createSseParser((frame) => received.push(frame));

  parser.feed("event: token\ndata: {broken-json}\n\n");
  assert.equal(received.length, 1);
  assert.equal(received[0].event, "error");
  assert.equal(received[0].data.code, "SSE_PARSE_ERROR");
});

test("applySseEventToAssistant accumulates evidence traces, charts, tokens, and completion", () => {
  let msg = createPendingAssistantMessage("a-1");

  msg = applySseEventToAssistant(msg, {
    event: "step",
    data: { status: "running", label: "Menjalankan query analitik transaksi..." },
  });
  assert.equal(msg.activeStep, "Menjalankan query analitik transaksi...");

  msg = applySseEventToAssistant(msg, {
    event: "sql_trace",
    data: {
      purpose: "Okt vs Nov",
      sql: "SELECT 1 AS total",
      columns: ["total"],
      rows: [{ total: 1 }],
      row_count: 1,
      execution_ms: 4.5,
      ok: true,
    },
  });
  msg = applySseEventToAssistant(msg, {
    event: "doc_citation",
    data: {
      query: "GW_TIMEOUT_504",
      citations: [
        {
          source_file: "SOP_Penanganan_Transaksi_Gagal.pdf",
          section_title: "3.2 Timeout",
          page_or_part: "Hal. 1",
          score: 0.92,
          excerpt: "Auto-Reversal 1x24 jam",
        },
      ],
    },
  });
  msg = applySseEventToAssistant(msg, {
    event: "chart",
    data: {
      chart_type: "bar",
      title: "Perbandingan",
      x_key: "month",
      series: [{ key: "rate", label: "Rate (%)" }],
      data: [{ month: "2026-11", rate: 7.54 }],
    },
  });
  msg = applySseEventToAssistant(msg, { event: "token", data: { delta: "Failure rate " } });
  msg = applySseEventToAssistant(msg, { event: "token", data: { delta: "7,54%." } });
  msg = applySseEventToAssistant(msg, {
    event: "done",
    data: { thread_id: "t-99", turn_ms: 1420 },
  });

  assert.equal(msg.status, "done");
  assert.equal(msg.activeStep, null);
  assert.equal(msg.content, "Failure rate 7,54%.");
  assert.equal(msg.sqlTraces.length, 1);
  assert.equal(msg.docCitations.length, 1);
  assert.equal(msg.charts.length, 1);
  assert.equal(msg.turnMs, 1420);
});

test("applySseEventToAssistant transitions cleanly on backend error frame", () => {
  let msg = createPendingAssistantMessage("a-err");
  msg = applySseEventToAssistant(msg, {
    event: "error",
    data: { code: "LLM_NOT_CONFIGURED", message: "API key belum diatur." },
  });
  assert.equal(msg.status, "error");
  assert.equal(msg.activeStep, null);
  assert.deepEqual(msg.error, {
    code: "LLM_NOT_CONFIGURED",
    message: "API key belum diatur.",
  });
});

test("normalizeChartSpec validates numeric series and rejects malformed specs", () => {
  const valid = normalizeChartSpec({
    chart_type: "pie",
    title: "Distribusi Kanal",
    x_key: "channel",
    series: [
      { key: "tx_count" },
      { key: "extra_ignored_for_pie" },
    ],
    data: [
      { channel: "QRIS", tx_count: 5200, extra_ignored_for_pie: 1 },
      { channel: "Virtual Account", tx_count: 4100, extra_ignored_for_pie: 2 },
    ],
  });
  assert.equal(valid.ok, true);
  assert.equal(valid.chart.series.length, 1);
  assert.equal(valid.chart.series[0].label, "tx_count");

  assert.equal(normalizeChartSpec(null).ok, false);
  assert.equal(
    normalizeChartSpec({
      chart_type: "radar",
      title: "X",
      x_key: "a",
      series: [{ key: "v" }],
      data: [{ a: "1", v: 10 }],
    }).ok,
    false,
  );
  assert.equal(
    normalizeChartSpec({
      chart_type: "bar",
      title: "Non-numeric",
      x_key: "month",
      series: [{ key: "rate" }],
      data: [{ month: "2026-11", rate: "7.54%" }],
    }).ok,
    false,
  );
});
