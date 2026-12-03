import assert from "node:assert/strict";
import test from "node:test";
import {
  extractInlineCitations,
  normalizeMarkdown,
} from "../src/lib/citation-parser.mjs";

test("normalizeMarkdown separates collapsed bold spans without touching italic bold", () => {
  assert.equal(
    normalizeMarkdown("**Sumber kenaikannya****Detail per kanal**"),
    "**Sumber kenaikannya**\n\n**Detail per kanal**",
  );
  assert.equal(normalizeMarkdown("***tebal miring***"), "***tebal miring***");
});

test("extractInlineCitations replaces inline [Sumber: ...] tags with deduplicated numbered links", () => {
  const input =
    "Gunakan Auto-Reversal maks 1x24 jam [Sumber: SOP_Penanganan_Transaksi_Gagal.pdf, 3.2 Timeout, Hal. 1]. " +
    "Tidak perlu eskalasi L2 [Sumber: Kamus_Kode_Error_dan_SLA_Kanal.docx, INVALID_PIN, Bagian 6]. " +
    "Ulangi aturan yang sama [Sumber: SOP_Penanganan_Transaksi_Gagal.pdf, 3.2 Timeout, Hal. 1].";

  const { formattedMarkdown, citations } = extractInlineCitations(input);

  assert.equal(citations.length, 2);
  assert.deepEqual(citations[0], {
    index: 1,
    raw: "SOP_Penanganan_Transaksi_Gagal.pdf, 3.2 Timeout, Hal. 1",
    sourceFile: "SOP_Penanganan_Transaksi_Gagal.pdf",
    section: "3.2 Timeout",
    pageOrPart: "Hal. 1",
  });
  assert.deepEqual(citations[1], {
    index: 2,
    raw: "Kamus_Kode_Error_dan_SLA_Kanal.docx, INVALID_PIN, Bagian 6",
    sourceFile: "Kamus_Kode_Error_dan_SLA_Kanal.docx",
    section: "INVALID_PIN",
    pageOrPart: "Bagian 6",
  });
  assert.ok(!formattedMarkdown.includes("[Sumber:"));
  assert.ok(formattedMarkdown.includes("[1](#sumber-1)"));
  assert.ok(formattedMarkdown.includes("[2](#sumber-2)"));
});
