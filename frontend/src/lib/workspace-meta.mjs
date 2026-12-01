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
    sample: "Berapa total transaksi pada bulan ini dan kanal mana tertinggi?",
  },
  {
    code: "B",
    title: "Trend & Comparison",
    sample: "Bagaimana perbandingan volume & tingkat keberhasilan 3 bulan terakhir?",
  },
  {
    code: "C",
    title: "Problem Investigation",
    sample: "Mengapa tingkat kegagalan transaksi meningkat dibanding bulan sebelumnya?",
  },
  {
    code: "D",
    title: "Document-based SOP",
    sample: "Apa prosedur penanganan transaksi gagal berdasarkan dokumen SOP?",
  },
  {
    code: "E",
    title: "Follow-up & Synthesis",
    sample: "Sejak kapan anomali terjadi dan dokumen mana yang menjelaskan polanya?",
  },
];
