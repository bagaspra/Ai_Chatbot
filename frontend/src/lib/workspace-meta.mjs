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
    sample: "Bisa bantu tampilkan total transaksi bulan ini? Saya juga ingin tahu berapa banyak yang gagal.",
  },
  {
    code: "B",
    title: "Trend & Comparison",
    sample: "Tolong bandingkan tren transaksi dan tingkat keberhasilan tiga bulan terakhir, sekalian tampilkan grafiknya.",
  },
  {
    code: "C",
    title: "Problem Investigation",
    sample: "Mengapa kegagalan bulan November naik dibanding Oktober? Tolong jelaskan per kanal, provider, dan kode error.",
  },
  {
    code: "D",
    title: "Document-based SOP",
    sample: "Kalau ada transaksi yang gagal karena GW_TIMEOUT_504, prosedurnya bagaimana? Apa bedanya Auto-Reversal dengan Manual Refund?",
  },
  {
    code: "E",
    title: "Follow-up & Synthesis",
    sample: "Lonjakan error Virtual Account mulai tanggal berapa, apa penyebabnya, dan dokumen mana yang menjelaskannya?",
  },
];
