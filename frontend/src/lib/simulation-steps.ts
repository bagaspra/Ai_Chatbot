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
  fromLabel: string;
  toLabel: string;
  modulePath: string;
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
    phase: "1. Input Pengguna",
    title: "User Mengirim Pertanyaan di Ruang Chat",
    activeNode: "frontend",
    fromLabel: "Pengguna (Keyboard / Enter)",
    toLabel: "Next.js Chat Workspace",
    modulePath: "frontend/src/components/chat/chat-workspace.tsx",
    inputLabel: "Teks Pertanyaan Pengguna",
    inputPayload: `"Kenapa failure rate November 2026 naik drastis? Apa akar masalahnya dan apakah melanggar SLA?"`,
    outputLabel: "HTTP POST Payload (JSON) + SSE Stream Request",
    outputPayload: `POST /api/chat/stream
{
  "thread_id": "thr_demo_2026_11",
  "message": "Kenapa failure rate November 2026 naik drastis? ...",
  "provider": "deepseek"
}`,
    purpose:
      "Frontend langsung menampilkan bubble pesan user, mengunci tombol kirim agar tidak double-submit, lalu membuka koneksi streaming satu arah (Server-Sent Events) ke backend FastAPI.",
    guardrailNote:
      "Validasi input kosong & pengaman IME composition (Enter tidak langsung terkirim saat masih mengetik karakter khusus).",
  },
  {
    id: 2,
    phase: "2. API Gateway & Routing",
    title: "FastAPI Memvalidasi Request & Membuka Stream SSE",
    activeNode: "fastapi",
    fromLabel: "Next.js Frontend",
    toLabel: "FastAPI SSE Endpoint",
    modulePath: "backend/app/api/chat.py",
    inputLabel: "ChatStreamRequest (Pydantic Schema)",
    inputPayload: `thread_id = "thr_demo_2026_11"
provider  = "deepseek" (atau "openrouter" 3-model fallback)`,
    outputLabel: "SSE Event Awal + Eksekusi Graph Async",
    outputPayload: `event: status
data: {"step": "Memahami pertanyaan dan memeriksa memori sesi..."}`,
    purpose:
      "FastAPI memvalidasi struktur payload lewat Pydantic, memilih provider LLM yang diminta (DeepSeek atau OpenRouter dengan 3 model cadangan otomatis), lalu meneruskan thread_id ke LangGraph tanpa memblokir event loop.",
    guardrailNote:
      "Dipasang step-buffer 180 karakter di layer SSE: kalimat basa-basi LLM sebelum memanggil tool (mis. 'Saya akan menghitung...') otomatis ditahan agar layar tetap bersih.",
  },
  {
    id: 3,
    phase: "3. Memori & Penalaran Awal",
    title: "LangGraph Memuat Memori Sesi & Grounding Skema",
    activeNode: "agent",
    secondaryNode: "sqlite",
    fromLabel: "FastAPI + SqliteSaver",
    toLabel: "LangGraph StateGraph (Node: agent)",
    modulePath: "backend/app/agent/graph.py & prompts.py",
    inputLabel: "Riwayat Sesi (SqliteSaver) + Skema DuckDB Dinamis",
    inputPayload: `Checkpoint thread_id="thr_demo_2026_11": 0 pesan sebelumnya
Tabel tersedia: transactions (15.200 baris), monthly_summary, channel_breakdown
Tools: [query_operational_data, search_operational_docs, generate_chart]`,
    outputLabel: "Keputusan ReAct Putaran #1 (Tool Call SQL)",
    outputPayload: `Thought: Pertanyaan minta penyebab lonjakan November 2026.
         Cek dulu angka pastinya per bulan & kanal di DuckDB!
Action : query_operational_data(sql="SELECT month, channel, ...")`,
    purpose:
      "Node agent tidak langsung menebak jawaban. Ia membaca daftar tabel DuckDB yang disuntikkan ke system prompt dan memutuskan langkah investigasi pertama: menarik fakta angka terlebih dahulu.",
    guardrailNote:
      "Single ReAct Agent (bukan router kaku SQL-vs-RAG), sehingga agen bebas menggabungkan SQL + pencarian dokumen + grafik dalam satu giliran.",
  },
  {
    id: 4,
    phase: "4. Eksekusi Tool #1 — Analitik SQL",
    title: "DuckDB Menjalankan Query OLAP Secara Read-Only",
    activeNode: "duckdb",
    fromLabel: "LangGraph (Node: tools)",
    toLabel: "DuckDB Local (data/analytics.duckdb)",
    modulePath: "backend/app/data/duckdb_repo.py",
    inputLabel: "SQL Query dari Agen",
    inputPayload: `SELECT strftime(timestamp, '%Y-%m') AS month, channel,
       COUNT(*) AS total_tx,
       ROUND(100.0 * SUM(CASE WHEN status='FAILED' THEN 1 ELSE 0 END) / COUNT(*), 2) AS fail_pct
FROM transactions
WHERE strftime(timestamp, '%Y-%m') IN ('2026-10', '2026-11')
GROUP BY 1, 2 ORDER BY 1, fail_pct DESC`,
    outputLabel: "Hasil Query + SSE Event sql_trace (12 ms)",
    outputPayload: `2026-10 | Overall         | fail_pct =  3.82%
2026-11 | Overall         | fail_pct =  7.54%
2026-11 | Virtual Account | fail_pct = 17.01% (Dominan: GW_TIMEOUT_504, BANK_BCA_VA)`,
    purpose:
      "DuckDB menghitung agregasi atas 15.200 baris transaksi dalam belasan milidetik. Hasil tabel mentah dikembalikan ke agen sekaligus dikirim ke UI sebagai bukti Jejak Eksekusi SQL.",
    guardrailNote:
      "Koneksi dikunci read_only=True, menolak semua perintah selain SELECT/WITH, membatasi hasil maksimal 50 baris, dan mendukung self-correction SQL maksimal 3 kali jika ada syntax error.",
  },
  {
    id: 5,
    phase: "5. Siklus Balik ReAct (Observation)",
    title: "Agen Membaca Temuan SQL & Memutuskan Cari Dokumen",
    activeNode: "agent",
    fromLabel: "Hasil Tool DuckDB",
    toLabel: "LangGraph StateGraph (Node: agent — Putaran #2)",
    modulePath: "backend/app/agent/graph.py",
    inputLabel: "Observation dari DuckDB",
    inputPayload: `Anomali terkonfirmasi:
- Virtual Account Nov 2026 melonjak ke 17.01%
- Error dominan: GW_TIMEOUT_504 & RATE_LIMIT_429 pada BANK_BCA_VA`,
    outputLabel: "Keputusan ReAct Putaran #2 (Tool Call RAG)",
    outputPayload: `Thought: Angka sudah jelas, tapi penyebab teknis & batas SLA ada di dokumen SOP/insiden.
Action : search_operational_docs(
           query="GW_TIMEOUT_504 BANK_BCA_VA Virtual Account SLA November 2026"
         )`,
    purpose:
      "Inilah inti kekuatan LangGraph cyclic loop (agent <-> tools). Agen memakai hasil temuan SQL sebagai kata kunci pencarian yang jauh lebih tajam untuk langkah RAG berikutnya.",
    guardrailNote:
      "Total putaran tool dibatasi maksimal 6 kali (tool_round_cap) agar agen tidak pernah terjebak infinite loop.",
  },
  {
    id: 6,
    phase: "6. Eksekusi Tool #2 — Hybrid RAG",
    title: "Qdrant + FastEmbed Mencari Akar Masalah & Batas SLA",
    activeNode: "qdrant",
    fromLabel: "LangGraph (Node: tools)",
    toLabel: "Qdrant Local + FastEmbed (Dense + BM25)",
    modulePath: "backend/app/data/qdrant_repo.py",
    inputLabel: "Query Pencarian Hibrida (Tanpa API Eksternal)",
    inputPayload: `Dense (MiniLM Multilingual 384d): menangkap makna "lonjakan gagal & batas SLA"
Sparse (BM25)                   : mencocokkan kode persis "GW_TIMEOUT_504", "BANK_BCA_VA"
Fusion                          : Reciprocal Rank Fusion (RRF), top_k = 5`,
    outputLabel: "Top Chunks + Metadata Sitasi (RRF Score)",
    outputPayload: `[1] Laporan_Insiden_Operasional_Gateway.txt (INC-2026-1112):
    Rilis GW-REL-2026.11.12 menurunkan max_pool_connections 200 -> 25 di BANK_BCA_VA
    (12-26 Nov). Hotfix GW-HF-2026.11.27 memulihkan VA ke 2.47%.
[2] Kamus_Kode_Error_dan_SLA_Kanal.docx (Bagian SLA Virtual Account):
    Batas SLA P1 Virtual Account = 8% (17.01% -> MELANGGAR SLA P1).`,
    purpose:
      "Menggabungkan kecerdasan semantik bahasa Indonesia (Dense) dengan ketepatan kode teknis (BM25) secara lokal di CPU (biaya Rp 0). Setiap potongan membawa metadata file dan bagian untuk sitasi.",
    guardrailNote:
      "Evaluasi kuantitatif membuktikan Hybrid Search meningkatkan MRR dari 0,8889 (Dense saja) menjadi 0,9167 dengan Hit@5 = 100%.",
  },
  {
    id: 7,
    phase: "7. Eksekusi Tool #3 — Visualisasi",
    title: "Agen Menyusun Spesifikasi Grafik Interaktif",
    activeNode: "chart",
    fromLabel: "LangGraph (Node: agent -> tools — Putaran #3)",
    toLabel: "Tool generate_chart (JSON Schema)",
    modulePath: "backend/app/agent/tools.py",
    inputLabel: "Data Numerik Terverifikasi dari DuckDB",
    inputPayload: `title  : "Tren Failure Rate Bulanan (Agu - Nov 2026)"
type   : "bar"
series : [Agu: 3.10%, Sep: 3.65%, Okt: 3.82%, Nov: 7.54%]`,
    outputLabel: "SSE Event chart_spec Tervalidasi",
    outputPayload: `event: chart
data: {
  "chart_type": "bar",
  "title": "Tren Failure Rate Bulanan (Agu - Nov 2026)",
  "x_key": "month",
  "y_keys": ["failure_rate_pct"],
  "data": [{"month": "2026-08", "failure_rate_pct": 3.1}, ...]
}`,
    purpose:
      "Daripada menyuruh LLM menggambar kode HTML/SVG yang rawan rusak, agen cukup mengeluarkan JSON terstruktur. Frontend merendernya memakai komponen Recharts yang responsif dan interaktif.",
    guardrailNote:
      "Semua angka dalam chart wajib berasal dari hasil query DuckDB di sesi yang sama — dilarang mengarang titik data.",
  },
  {
    id: 8,
    phase: "8. Sintesis & Simpan Memori",
    title: "Agen Merangkum Jawaban Berbukti & Menyimpan Checkpoint",
    activeNode: "agent",
    secondaryNode: "sqlite",
    fromLabel: "Bukti SQL + Chunks Qdrant + Chart JSON",
    toLabel: "DeepSeek / OpenRouter LLM + SqliteSaver",
    modulePath: "backend/app/agent/runtime.py",
    inputLabel: "Seluruh Bukti Terverifikasi di StateGraph",
    inputPayload: `- Angka DuckDB: 3.82% -> 7.54%, Virtual Account 17.01%
- Insiden Qdrant: INC-2026-1112 (pool 200 -> 25), SLA P1 8%
- Chart JSON: siap tampil`,
    outputLabel: "Stream Token Jawaban + Checkpoint Tersimpan di SQLite",
    outputPayload: `event: token -> "Lonjakan failure rate November 2026 (3,82% menjadi 7,54%) dipicu oleh..."
                 "...melanggar batas SLA P1 sebesar 8% [Sumber: Kamus_Kode_Error...]"
SqliteSaver  -> COMMIT state ke data/checkpoints.sqlite (thread_id="thr_demo_2026_11")`,
    purpose:
      "LLM menyusun jawaban bahasa Indonesia yang runtut dari gabungan bukti SQL dan dokumen, sambil menandai sumber dengan tag sitasi. Di saat yang sama, SqliteSaver menyimpan seluruh riwayat agar pertanyaan lanjutan tetap nyambung.",
    guardrailNote:
      "Teruji pada 15 skenario Golden Dataset: 100% Fact Match (15/15) dan Faithfulness 1,000 tanpa halusinasi.",
  },
  {
    id: 9,
    phase: "9. Render Akhir di Layar User",
    title: "Frontend Menampilkan Jawaban, Grafik, Toggletip Sitasi & Jejak SQL",
    activeNode: "response",
    fromLabel: "FastAPI SSE Stream (event: token, chart, sql, citation, done)",
    toLabel: "Layar Pengguna (Next.js UI)",
    modulePath: "frontend/src/components/chat/markdown-content.tsx & evidence-trace.tsx",
    inputLabel: "Gabungan SSE Events yang Diterima Browser",
    inputPayload: `- Markdown teks dengan tag [Sumber: ...]
- Payload chart_spec (Recharts)
- Daftar query SQL + hasil eksekusi
- Metadata 2 dokumen sumber Qdrant`,
    outputLabel: "Tampilan Akhir yang Bersih & Dapat Diaudit",
    outputPayload: `1. Jawaban ringkas dengan badge angka sitasi [1] [2] (hover/klik untuk baca sumber lengkap)
2. Grafik batang Recharts interaktif dengan tooltip
3. Panel lipat "Jejak Eksekusi SQL" & "Referensi Dokumen" untuk verifikasi instan`,
    purpose:
      "Memberikan pengalaman baca yang nyaman bagi tim operasional tanpa polusi teks sitasi panjang di tiap kalimat, namun tetap 100% transparan karena setiap angka dan klaim bisa diaudit dalam satu klik.",
    guardrailNote:
      "Parser sitasi mengubah [Sumber: ...] menjadi popover aksesibel (React 19 popoverTarget) dan seluruh transisi menghormati prefers-reduced-motion.",
  },
];
