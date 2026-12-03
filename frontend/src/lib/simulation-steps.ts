export type SimulationNodeId =
  | "frontend"
  | "fastapi"
  | "agent"
  | "sqlite"
  | "duckdb"
  | "qdrant"
  | "chart"
  | "response";

export interface SimulationStep {
  id: number;
  phase: string;
  title: string;
  activeNode: SimulationNodeId;
  secondaryNode?: SimulationNodeId;
  activeConnector?: "ui-api" | "api-graph" | "agent-tools" | "tools-agent" | "graph-ui";
  fromLabel: string;
  toLabel: string;
  inputLabel: string;
  inputPayload: string;
  outputLabel: string;
  outputPayload: string;
  purpose: string;
  guardrailNote: string;
}

export const SIMULATION_QUESTION =
  "Kenapa failure rate November 2026 naik drastis? Apa akar masalahnya dan apakah melanggar SLA?";

export const SIMULATION_STEPS: SimulationStep[] = [
  {
    id: 1,
    phase: "Input User",
    title: "User Mengirim Pertanyaan",
    activeNode: "frontend",
    fromLabel: "Pengguna",
    toLabel: "Next.js UI",
    inputLabel: "Teks Pertanyaan",
    inputPayload: `"Kenapa failure rate November 2026 naik drastis? Apa akar masalahnya dan apakah melanggar SLA?"`,
    outputLabel: "Request SSE ke Backend",
    outputPayload: `POST /api/chat/stream
{ "thread_id": "thr_demo_11", "provider": "deepseek", "message": "..." }`,
    purpose:
      "Frontend menampilkan pesan user dan membuka jalur streaming satu arah (SSE) agar proses berpikir AI bisa terlihat real-time.",
    guardrailNote:
      "Tombol kirim otomatis dikunci selama proses berjalan agar tidak terjadi pengiriman ganda.",
  },
  {
    id: 2,
    phase: "API Gateway",
    title: "FastAPI Validasi & Pilih Provider LLM",
    activeNode: "fastapi",
    activeConnector: "ui-api",
    fromLabel: "Next.js UI",
    toLabel: "FastAPI SSE",
    inputLabel: "JSON Request",
    inputPayload: `thread_id: "thr_demo_11"
provider : "deepseek" (atau "openrouter" 3-model fallback)`,
    outputLabel: "Event Status Awal",
    outputPayload: `event: status
data : "Memahami pertanyaan dan memeriksa memori sesi..."`,
    purpose:
      "FastAPI memvalidasi request, memilih model LLM yang dipakai, lalu meneruskan sesi ke LangGraph secara asynchronous.",
    guardrailNote:
      "Dilengkapi buffer 180 karakter agar kalimat basa-basi LLM sebelum memanggil tool tidak muncul di layar.",
  },
  {
    id: 3,
    phase: "Penalaran Awal",
    title: "ReAct Agent Baca Memori & Tentukan Langkah 1",
    activeNode: "agent",
    secondaryNode: "sqlite",
    activeConnector: "api-graph",
    fromLabel: "FastAPI + SqliteSaver",
    toLabel: "LangGraph ReAct Agent",
    inputLabel: "Memori Sesi + Daftar Skema Tabel",
    inputPayload: `Riwayat chat : 0 pesan (sesi baru)
Tabel DuckDB : transactions (15.200 baris), monthly_summary, channel_breakdown`,
    outputLabel: "Keputusan Putaran #1 (Panggil SQL)",
    outputPayload: `Thought: Cek dulu angka failure rate Okt vs Nov 2026 di DuckDB.
Action : query_operational_data("SELECT month, channel, ...")`,
    purpose:
      "Agen tidak langsung menebak. Ia melihat skema tabel yang tersedia lalu memutuskan untuk mengecek angka pastinya lebih dulu.",
    guardrailNote:
      "Memakai Single ReAct Agent (bukan router kaku SQL vs RAG), jadi agen bisa menggabungkan SQL, dokumen, dan grafik dalam satu giliran.",
  },
  {
    id: 4,
    phase: "Tool 1 - SQL",
    title: "DuckDB Hitung Angka Transaksi (Read-Only)",
    activeNode: "duckdb",
    activeConnector: "agent-tools",
    fromLabel: "ReAct Agent",
    toLabel: "DuckDB OLAP",
    inputLabel: "Query SQL dari Agen",
    inputPayload: `SELECT month, channel, ROUND(100.0 * failed / total, 2) AS fail_pct
FROM transactions
WHERE month IN ('2026-10', '2026-11') GROUP BY 1, 2`,
    outputLabel: "Hasil Tabel (12 ms)",
    outputPayload: `2026-10 | Overall         | 3.82%
2026-11 | Overall         | 7.54%
2026-11 | Virtual Account | 17.01% (GW_TIMEOUT_504, BANK_BCA_VA)`,
    purpose:
      "DuckDB menghitung agregasi 15.200 transaksi dalam belasan milidetik dan mengirimkan hasilnya sebagai bukti angka nyata.",
    guardrailNote:
      "Koneksi dikunci read_only=True, hanya mengizinkan SELECT/WITH, maksimal 50 baris, dan otomatis retry hingga 3x jika SQL error.",
  },
  {
    id: 5,
    phase: "Siklus Balik",
    title: "Agent Baca Hasil SQL & Lanjut Cari Dokumen",
    activeNode: "agent",
    activeConnector: "tools-agent",
    fromLabel: "Hasil DuckDB",
    toLabel: "ReAct Agent (Putaran #2)",
    inputLabel: "Temuan Anomali SQL",
    inputPayload: `Virtual Account Nov 2026 melonjak ke 17.01%
Error terbanyak: GW_TIMEOUT_504 pada BANK_BCA_VA`,
    outputLabel: "Keputusan Putaran #2 (Panggil RAG)",
    outputPayload: `Thought: Angka sudah ketemu, sekarang cari akar masalah & batas SLA di dokumen.
Action : search_operational_docs("GW_TIMEOUT_504 BANK_BCA_VA SLA")`,
    purpose:
      "Hasil SQL dipakai agen untuk menyusun kata kunci pencarian dokumen yang jauh lebih tepat sasaran.",
    guardrailNote:
      "Jumlah putaran loop dibatasi maksimal 6 kali agar agen tidak pernah berputar tanpa henti.",
  },
  {
    id: 6,
    phase: "Tool 2 - RAG",
    title: "Qdrant Hybrid Search Cari Insiden & SLA",
    activeNode: "qdrant",
    activeConnector: "agent-tools",
    fromLabel: "ReAct Agent",
    toLabel: "Qdrant + FastEmbed",
    inputLabel: "Pencarian Hibrida Lokal (CPU)",
    inputPayload: `Dense (MiniLM) : tangkap makna "lonjakan gagal & batas SLA"
Sparse (BM25)  : cocokkan kode persis "GW_TIMEOUT_504", "BANK_BCA_VA"`,
    outputLabel: "2 Dokumen Teratas (RRF Fusion)",
    outputPayload: `[1] Insiden INC-2026-1112: pool BANK_BCA_VA turun 200 -> 25 (12-26 Nov),
    pulih ke 2.47% setelah hotfix GW-HF-2026.11.27.
[2] Kamus SLA: batas P1 Virtual Account = 8% (17.01% melanggar SLA).`,
    purpose:
      "Menggabungkan pencarian makna kalimat (Dense) dan kecocokan kode teknis (BM25) secara lokal tanpa biaya API embedding.",
    guardrailNote:
      "Hybrid Search terbukti menaikkan akurasi ranking (MRR) dari 0,8889 menjadi 0,9167 dengan Hit@5 = 100%.",
  },
  {
    id: 7,
    phase: "Siklus Balik",
    title: "Agent Baca Hasil Qdrant & Putuskan Buat Grafik",
    activeNode: "agent",
    activeConnector: "tools-agent",
    fromLabel: "Hasil Qdrant RAG",
    toLabel: "ReAct Agent (Putaran #3)",
    inputLabel: "Observation dari Qdrant + DuckDB",
    inputPayload: `- Angka DuckDB : 3.82% -> 7.54%, Virtual Account 17.01%
- Dokumen Qdrant: INC-2026-1112 + melanggar SLA P1 (8%)`,
    outputLabel: "Keputusan Putaran #3 (Panggil Chart)",
    outputPayload: `Thought: Data angka & penyebab sudah lengkap. Buat grafik tren agar mudah dibaca.
Action : generate_chart(chart_type="bar", title="Tren Failure Rate Bulanan", ...)`,
    purpose:
      "Setiap hasil tool selalu kembali ke LLM dulu (bukan loncat antar-tool). Setelah melihat bukti sudah lengkap, LLM-lah yang memutuskan apakah perlu membuat grafik.",
    guardrailNote:
      "Di LangGraph, antar-tool tidak pernah berkomunikasi langsung - semua keputusan tetap melewati node agent.",
  },
  {
    id: 8,
    phase: "Tool 3 - Chart",
    title: "Susun Spesifikasi Grafik Interaktif",
    activeNode: "chart",
    activeConnector: "agent-tools",
    fromLabel: "ReAct Agent",
    toLabel: "Tool Generate Chart",
    inputLabel: "Angka Terverifikasi dari DuckDB",
    inputPayload: `Tipe : bar chart
Data : Agu 3.10% | Sep 3.65% | Okt 3.82% | Nov 7.54%`,
    outputLabel: "JSON Chart untuk Recharts",
    outputPayload: `{ "chart_type": "bar", "title": "Tren Failure Rate Bulanan",
  "data": [{"month": "2026-10", "fail_pct": 3.82}, {"month": "2026-11", "fail_pct": 7.54}] }`,
    purpose:
      "Tool memvalidasi struktur JSON dari LLM agar frontend bisa langsung merender grafik Recharts yang rapi dan responsif.",
    guardrailNote:
      "Setiap titik data grafik wajib berasal dari query DuckDB, bukan angka karangan LLM.",
  },
  {
    id: 9,
    phase: "Sintesis & Memori",
    title: "Rangkum Jawaban & Simpan Riwayat Sesi",
    activeNode: "agent",
    secondaryNode: "sqlite",
    activeConnector: "tools-agent",
    fromLabel: "Bukti SQL + Qdrant + Chart",
    toLabel: "LLM + SqliteSaver",
    inputLabel: "Kumpulan Bukti Lengkap",
    inputPayload: `- DuckDB : 3.82% -> 7.54%, Virtual Account 17.01%
- Qdrant : INC-2026-1112 (pool 200 -> 25), batas SLA P1 8%
- Chart  : JSON grafik siap tampil`,
    outputLabel: "Stream Jawaban + Simpan Checkpoint",
    outputPayload: `Token  : "Lonjakan failure rate Nov 2026 dipicu insiden INC-2026-1112 [1]..."
SQLite : Checkpoint thread_id="thr_demo_11" tersimpan permanen`,
    purpose:
      "Setelah tool grafik selesai, alur kembali sekali lagi ke LLM untuk merangkum seluruh bukti menjadi jawaban akhir sekaligus menyimpan memori ke SQLite.",
    guardrailNote:
      "Hasil uji 15 skenario Golden Dataset mencapai 100% Fact Match (15/15) dan Faithfulness 1,000.",
  },
  {
    id: 10,
    phase: "Layar User",
    title: "Tampilkan Jawaban, Grafik & Bukti Audit",
    activeNode: "response",
    activeConnector: "graph-ui",
    fromLabel: "FastAPI SSE Stream",
    toLabel: "Layar Pengguna",
    inputLabel: "Stream Event (token, chart, sql, citation)",
    inputPayload: `Teks jawaban + JSON grafik + query SQL + 2 metadata dokumen`,
    outputLabel: "Tampilan Akhir di Chat",
    outputPayload: `- Jawaban bersih dengan tombol sitasi kecil [1] [2] (hover/klik)
- Grafik Recharts interaktif
- Panel lipat Jejak SQL & Sumber Dokumen`,
    purpose:
      "Pengguna langsung mendapat jawaban ringkas yang nyaman dibaca, namun tetap bisa mengaudit setiap angka dan dokumen sumbernya.",
    guardrailNote:
      "Tag sumber otomatis diubah menjadi popover ringkas agar layar tetap bersih tanpa mengurangi transparansi.",
  },
];
