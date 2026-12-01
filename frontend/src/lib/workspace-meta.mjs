export function resolveApiBaseUrl(rawEnvValue) {
  const trimmed = typeof rawEnvValue === "string" ? rawEnvValue.trim() : "";
  if (!trimmed) {
    return "http://localhost:8000";
  }
  return trimmed.replace(/\/+$/, "");
}

export const QUESTION_CATEGORIES = [
  {
    code: "A",
    title: "Data Exploration",
    sample: "Berapa total transaksi pada bulan November 2026, distribusi statusnya, dan kanal mana yang volumenya tertinggi?",
  },
  {
    code: "B",
    title: "Trend & Comparison",
    sample: "Bandingkan tren volume transaksi dan tingkat keberhasilan (success rate) selama 3 bulan terakhir beserta grafiknya.",
  },
  {
    code: "C",
    title: "Problem Investigation",
    sample: "Mengapa tingkat kegagalan transaksi pada bulan November 2026 meningkat dibanding Oktober 2026? Tunjukkan drill-down datanya.",
  },
  {
    code: "D",
    title: "Document-based SOP",
    sample: "Bagaimana prosedur SOP penanganan transaksi gagal akibat GW_TIMEOUT_504 dan apa bedanya Auto-Reversal dengan Manual Refund?",
  },
  {
    code: "E",
    title: "Follow-up & Synthesis",
    sample: "Sejak tanggal berapa lonjakan error pada Virtual Account terjadi, provider mana penyebabnya, dan dokumen apa yang menjelaskannya?",
  },
];
