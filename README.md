# Neural Operational Analytics — AI-Powered Data Analytics Chatbot

**Technical Test — AI Engineer (PT Neural Technologies Indonesia)**

Platform chatbot analitik operasional berbahasa Indonesia yang memungkinkan tim bisnis dan operasional mengeksplorasi data transaksi terstruktur, mencari prosedur SOP serta laporan insiden tidak terstruktur, menampilkan visualisasi grafik interaktif, dan melakukan investigasi akar masalah (*root-cause analysis*) lintas sumber secara transparan.

---

## 1. Kapabilitas Utama (Cakupan Kategori Pertanyaan A–E)

| Kategori | Fokus Pertanyaan | Mekanisme Sistem |
|---|---|---|
| **A. Data Exploration** | Total transaksi, nilai nominal (IDR), distribusi status, peringkat kanal | Eksekusi OLAP SQL `read_only=True` pada **DuckDB** |
| **B. Trend & Comparison** | Perbandingan *Month-over-Month*, *success rate* 3 bulan terakhir, pergeseran kategori | Agregasi `FILTER` / fungsi waktu DuckDB + grafik **Recharts** (`bar`/`line`/`pie`) |
| **C. Problem Investigation** | Drill-down lonjakan *failure rate* per kanal, provider, kode error, dan tanggal | Siklus multi-langkah SQL di dalam **LangGraph ReAct Agent** |
| **D. Document-based SOP** | Prosedur penanganan transaksi gagal, *Auto-Reversal* vs *Manual Refund*, target SLA | **Hybrid Search** (Multilingual Dense + BM25 RRF) di **Qdrant Local** dengan sitasi bagian/halaman |
| **E. Follow-up & Synthesis** | Pertanyaan berantai yang menggabungkan bukti angka SQL dengan penjelasan laporan insiden & kepatuhan SOP | Memori percakapan per sesi via **SqliteSaver** + sintesis lintas alat dalam satu putaran |

Setiap klaim angka dan prosedur dapat diaudit langsung oleh pengguna melalui **Collapsible SQL & Document Citation Evidence Drawer** pada tiap pesan asisten, ditambah **Data & Knowledge Explorer** untuk menelusuri skema tabel, contoh baris, dokumen terindeks, dan mengunggah file baru (`.csv`, `.xlsx`, `.pdf`, `.docx`, `.txt`, `.md`) secara *live*.

Kedalaman jawaban menyesuaikan pertanyaan: hitungan sederhana dijawab ringkas, sedangkan pertanyaan tren, investigasi, dan lintas sumber tetap menyertakan bukti angka, sitasi dokumen, dan drill-down.

---

## 2. Arsitektur Sistem & Keputusan Desain

```mermaid
flowchart TB
    subgraph UI["Frontend — Next.js 15.5 (TypeScript, Tailwind CSS, shadcn/ui, Recharts)"]
        Chat["Streaming Chat & Starter Prompts (A–E)"]
        Trace["Collapsible SQL & Citation Evidence Drawer"]
        Chart["Inline Recharts Visualizer (Bar / Line / Pie)"]
        Explorer["Data & Knowledge Explorer + Live Upload"]
    end

    subgraph API["Backend Transport — FastAPI (Thin REST & SSE Layer)"]
        StreamRoute["POST /api/chat/stream (Typed SSE)"]
        ThreadRoute["GET /api/threads & /api/threads/{id}"]
        SourceRoute["GET /api/sources & POST /api/sources/upload"]
        HealthRoute["GET /api/health"]
    end

    subgraph Agent["Orchestration — Thin LangGraph Single ReAct Agent"]
        Graph["Cyclic StateGraph (agent <-> tools)"]
        Prompt["Schema- & Document-Grounded System Prompt"]
        Tools["3 Orthogonal Tools + Bounded Retry Guardrails"]
        Memory["SqliteSaver Thread Checkpointer"]
    end

    subgraph Data["Embedded Storage — Pure Data Repositories"]
        DuckRepo["DuckDBRepository (OLAP SQL, read_only=True, LIMIT 50)"]
        QdrantRepo["QdrantHybridRepository (FastEmbed Dense + BM25 RRF)"]
    end

    UI -->|HTTP + SSE| API
    API --> Agent
    API --> Data
    Agent --> Data
```

### Mengapa Arsitektur Ini Dipilih? (*Key Engineering Trade-offs*)

1. **Single Cyclic ReAct Agent (`LangGraph StateGraph`), Bukan Binary Router atau Multi-Agent Swarm ([ADR-001](DECISIONS.md))**:
   - *Binary Router (`SQL vs RAG`)* gagal pada pertanyaan Kategori C & E yang mengharuskan agen mengisolasi anomali di SQL terlebih dahulu (mis. lonjakan `GW_TIMEOUT_504` pada `BANK_BCA_VA`), lalu mencari laporan insiden dan aturan eskalasi SOP pada giliran yang sama.
   - *Multi-Agent Swarm* melipatgandakan latensi 3–4x tanpa peningkatan akurasi dibanding satu *loop* `agent <-> tools` dengan 3 alat ortogonal (`query_operational_data`, `search_operational_docs`, `generate_chart`), pembatas *self-correction* SQL (maks. 3 kegagalan/giliran), dan batas putaran alat (maks. 6 putaran).
2. **DeepSeek Chat API + Local `FastEmbed` Hybrid Search di Qdrant Local ([ADR-002](DECISIONS.md))**:
   - Endpoint resmi DeepSeek (`https://api.deepseek.com`) hanya melayani `/chat/completions` (`deepseek-chat`) dan **tidak** menyediakan `/embeddings`.
   - Oleh karena itu, seluruh proses embedding dijalankan 100% lokal menggunakan **FastEmbed (ONNX Runtime CPU)** di **Qdrant Local**, memadukan vektor dense multibahasa (`paraphrase-multilingual-MiniLM-L12-v2`, 384-dim) dan vektor sparse leksikal (`Qdrant/bm25`) melalui **Reciprocal Rank Fusion (RRF)** agar tangguh menangkap makna Bahasa Indonesia sekaligus kode teknis persis (`GW_TIMEOUT_504`, `GW-HF-2026.11.27`, `SOP-OPS-014`).
3. **Embedded `DuckDB` Read-Only OLAP dengan Guardrail Berlapis ([ADR-003](DECISIONS.md))**:
   - Koneksi agen selalu dibuka dengan `read_only=True`, divalidasi secara statis (hanya mengizinkan `SELECT`/`WITH`, menolak seluruh kata kunci DDL/DML), dan dibungkus `LIMIT 50` agar aman dari mutasi data maupun luapan konteks LLM.
4. **Zero-Infra Modular Monolith dengan Penegakan Batas Arsitektur Otomatis ([ADR-004](DECISIONS.md))**:
   - Berjalan langsung dari *clone* repositori tanpa ketergantungan Docker daemon eksternal, sementara batas antar lapisan (`frontend` -> `api` -> `agent` -> `data`) diverifikasi otomatis oleh `scripts/check-arch.sh` terhadap `.harness/arch-rules.json`.

---

## 3. Evaluasi Kuantitatif (3-Layer Hybrid Evaluation)

Alih-alih hanya mengandalkan `RAGAS` murni—yang memiliki *blind spot* pada analitik SQL (jika agen menulis query SQL yang salah secara logika lalu menyalin angkanya dengan patuh, `RAGAS` tetap memberi *Faithfulness* `1.0`)—sistem ini diuji menggunakan **3-Layer Hybrid Evaluation Suite** ([backend/scripts/evaluate_system.py](backend/scripts/evaluate_system.py)) pada **15-Question Golden Dataset** ([backend/tests/eval/golden_dataset.json](backend/tests/eval/golden_dataset.json), 3 soal per Kategori A–E).

### Ringkasan Skor Aktual ([docs/eval_results.json](docs/eval_results.json))

| Lapisan Evaluasi | Metrik | Hasil Aktual | Catatan |
|---|---|---|---|
| **Layer 1 — Deterministic SQL & Facts** | Reference SQL Valid Rate | **100.0%** (`11/11`) | Seluruh kueri patuh guardrail `read_only=True` |
| | Reference Ground-Truth Match | **100.0%** (`11/11`) | Cocok terhadap fakta transaksi ter-seed (`15.200` baris) |
| **Layer 2 — Qdrant IR Ablation** | Dense-Only `Hit Rate@5` / `MRR` | **100.0%** / **0.8889** | Vektor dense multibahasa saja |
| | **Hybrid (Dense + BM25 RRF)** `Hit Rate@5` / `MRR` | **100.0%** / **0.9167** | **+0.0278 MRR lift** pada kueri berkode teknis/SOP |
| **Layer 3 — Live End-to-End (`deepseek-chat`)** | Live SQL Valid Rate | **100.0%** (`15/15`) | Nol kegagalan eksekusi SQL pada jawaban akhir |
| | Live Tool Recall | **96.7%** | Kategori A–D `100%`; pada `E3` agen menggunakan konteks dokumen dari memori *thread* `E2` |
| | Live Ground-Truth Fact Match | **100.0%** (`15/15`) | Seluruh angka & entitas kunci cocok di 15 soal |
| | RAGAS-Inspired **Faithfulness** | **0.997** | Dinilai oleh *independent structured judge* (`deepseek-chat`); satu soal C bernilai `0.95` karena total turunan rentang tanggal |
| | RAGAS-Inspired **Answer Completeness** | **1.000** | Mencakup jawaban langsung, rincian bukti, dan sitasi sumber |

### Rincian Skor Live End-to-End per Kategori

| Kategori | Jumlah Soal | Tool Recall | Fact Match Rate | Faithfulness | Completeness |
|---|---:|---:|---:|---:|---:|
| **A — Data Exploration** | 3 | 100.0% | 100.0% | 1.000 | 1.000 |
| **B — Trend & Comparison** | 3 | 100.0% | 100.0% | 1.000 | 1.000 |
| **C — Problem Investigation** | 3 | 100.0% | 100.0% | 0.983 | 1.000 |
| **D — Document-based SOP** | 3 | 100.0% | 100.0% | 1.000 | 1.000 |
| **E — Multi-Turn & Cross-Source** | 3 (berantai) | 83.3% | 100.0% | 1.000 | 1.000 |

---

## 4. Panduan Instalasi & Menjalankan Sistem (Quick Start)

### Prasyarat
- **Python 3.11+**
- **Node.js 20+** & **npm**
- **DeepSeek API Key** (`DEEPSEEK_API_KEY`)

### 1. Siapkan Environment & Dependensi Backend

```bash
# Buat virtual environment Python 3.11 dan pasang dependensi
python -m venv .venv

# Windows (PowerShell):
.\.venv\Scripts\Activate.ps1
# macOS / Linux / Git Bash:
# source .venv/bin/activate

pip install -r requirements.txt
```

Salin `.env.example` menjadi `.env` lalu isi `DEEPSEEK_API_KEY`:

```bash
cp .env.example .env
```

```env
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
```

### 2. Bangkitkan Dataset Operasional & Dokumen SOP (Idempoten)

```bash
python -m backend.scripts.seed_data --verify
```

Perintah ini menghasilkan secara deterministik di `data/raw/`:
- `transactions.csv` (`15.200` baris transaksi Payment Gateway Agustus–November 2026) & `monthly_kpi_summary.xlsx`
- `docs/SOP_Penanganan_Transaksi_Gagal.pdf` (`SOP-OPS-014`)
- `docs/Kamus_Kode_Error_dan_SLA_Kanal.docx` (`DOC-TECH-008`)
- `docs/Laporan_Insiden_Operasional_Gateway.txt` (`INC-2026-1112`)

*(Catatan: Saat backend pertama kali melayani kueri, `bootstrap_repositories()` secara otomatis mengindeks `data/raw/` ke DuckDB dan Qdrant Local).*

### 3. Jalankan Backend FastAPI (`http://localhost:8000`)

```bash
uvicorn backend.app.main:app --reload --port 8000
```

Cek kesiapan layanan di `http://localhost:8000/api/health`.

### 4. Jalankan Frontend Next.js (`http://localhost:3000`)

Buka terminal kedua:

```bash
cd frontend
npm install
npm run dev
```

Buka **`http://localhost:3000`** di browser.

---

## 5. Skenario Demo Langsung (Kategori A–E)

Saat mempresentasikan sistem secara langsung di `http://localhost:3000`:

1. **Inspeksi Sumber Data**: Klik tombol **Data & Dokumen** di kanan atas untuk meninjau skema tabel `transactions` (`15.200` baris, rentang tanggal, 5 baris contoh), daftar dokumen SOP/insiden di Qdrant, atau mengunggah file CSV/PDF tambahan secara *live*.
2. **Kategori A (Data Exploration)**:
   > *"Bisa bantu tampilkan total transaksi bulan ini? Saya juga ingin tahu berapa banyak yang gagal."*
3. **Kategori B (Trend & Visualisasi Grafik)**:
   > *"Tolong bandingkan tren transaksi dan tingkat keberhasilan tiga bulan terakhir, sekalian tampilkan grafiknya."*
4. **Kategori C (Investigasi Masalah)**:
   > *"Mengapa kegagalan bulan November naik dibanding Oktober? Tolong jelaskan per kanal, provider, dan kode error."*
5. **Kategori D (Pertanyaan Dokumen & SOP)**:
   > *"Kalau ada transaksi yang gagal karena GW_TIMEOUT_504, prosedurnya bagaimana? Apa bedanya Auto-Reversal dengan Manual Refund?"*
6. **Kategori E (Pertanyaan Lanjutan Lintas Sumber pada Thread yang Sama)**:
   > *"Lonjakan error Virtual Account mulai tanggal berapa, apa penyebabnya, dan dokumen mana yang menjelaskannya?"*
7. Buka panel **Jejak Eksekusi SQL** dan **Sitasi Dokumen Operasional & SOP** di bawah jawaban untuk memperlihatkan kueri SQL read-only beserta kutipan bab/halaman dokumen sumber.

---

## 6. Struktur Repositori & Perintah Verifikasi

```text
├── backend/
│   ├── app/
│   │   ├── core/          # Konfigurasi pydantic-settings (.env)
│   │   ├── data/          # DuckDBRepository (read-only SQL) & QdrantHybridRepository (FastEmbed)
│   │   ├── agent/         # Thin LangGraph ReAct StateGraph, 3 tools, system prompt & SqliteSaver
│   │   ├── api/           # FastAPI thin routes (/api/health, /api/chat/stream SSE, /api/threads, /api/sources)
│   │   └── main.py        # FastAPI app factory & lifespan
│   ├── scripts/
│   │   ├── seed_data.py        # Generator deterministik transaksi CSV/XLSX & dokumen PDF/DOCX/TXT
│   │   └── evaluate_system.py  # 3-Layer Hybrid Evaluation CLI (--mode deterministic | full)
│   └── tests/             # 55 pytest unit, recall, E2E, dan evaluation benchmark tests
├── frontend/
│   ├── src/
│   │   ├── app/           # Next.js 15.5 App Router & modern CSS rules
│   │   ├── components/    # chat/, evidence/, charts/ (Recharts), sources/ (Data Explorer)
│   │   └── lib/           # Incremental SSE parser, DTO types & API client
│   └── tests/             # Unit test Node.js untuk SSE parser, turn reducer & chart validator
├── docs/                  # Spesifikasi arsitektur, quality scorecard, dan hasil evaluasi JSON
├── scripts/               # Otomasi verifikasi berlapis & pemeriksaan batas arsitektur
├── AGENTS.md              # Kontrak operasional & guardrail pengembangan
└── DECISIONS.md           # Architectural Decision Records (ADR-001 s/d ADR-005)
```

### Menjalankan Suite Pengujian & Evaluasi

```bash
# Verifikasi menyeluruh (ruff + pytest + tsc + eslint + frontend tests + next build + check-arch)
bash ./init.sh

# Evaluasi deterministik cepat tanpa panggilan API eksternal (SQL Ground-Truth + Dense vs Hybrid IR)
python -m backend.scripts.evaluate_system --mode deterministic

# Evaluasi penuh 3-Layer menggunakan live DeepSeek + LLM-as-a-Judge
python -m backend.scripts.evaluate_system --mode full
```
