# Neural Operational Analytics - AI-Powered Data Analytics Chatbot

> **Technical Assessment Submission**
> Prepared by **Bagas Prasetyo** for PT Neural Technologies Indonesia - AI Engineer technical test, December 2026.
> Submitted solely for evaluation purposes. All rights reserved.

**Technical Test - AI Engineer (PT Neural Technologies Indonesia)**

Platform chatbot analitik operasional berbahasa Indonesia untuk mengeksplorasi data transaksi, mencari prosedur SOP dan laporan insiden, menampilkan grafik, serta menelusuri akar masalah lintas sumber dalam satu percakapan.

## Apa yang bisa dilakukan

- Menjawab pertanyaan angka seperti total transaksi, nilai nominal, distribusi status, dan peringkat kanal.
- Membandingkan tren antar bulan dan menampilkan grafik batang, garis, atau pie.
- Menelusuri penyebab lonjakan kegagalan per kanal, provider, kode error, dan tanggal.
- Menjawab pertanyaan prosedur berdasarkan dokumen SOP dan laporan insiden, lengkap dengan sitasi bagian atau halaman.
- Melanjutkan percakapan dan menggabungkan bukti angka dengan penjelasan dokumen pada thread yang sama.

Setiap jawaban angka dapat diaudit melalui panel jejak SQL, dan setiap jawaban prosedur menyertakan sumber dokumennya. Pengguna juga dapat membuka **Data & Dokumen** untuk melihat skema tabel, daftar dokumen terindeks, dan mengunggah berkas baru (`.csv`, `.xlsx`, `.pdf`, `.docx`, `.txt`, `.md`).

## Arsitektur

![Arsitektur Alur Pertanyaan dan Alur Dataset](docs/architecture.svg)

Sistem dibagi menjadi dua alur horizontal yang juga dapat dicoba langkah demi langkah lewat menu **Simulation** (`/simulation`) di dalam aplikasi:

### 1. Alur Pertanyaan User (Query Flow)
1. **Next.js UI** mengirim pertanyaan pengguna dan membuka koneksi streaming satu arah (**SSE**).
2. **FastAPI SSE** memvalidasi payload, memilih provider LLM (**DeepSeek** atau **OpenRouter** dengan 3 model fallback otomatis), lalu meneruskan `thread_id` ke LangGraph.
3. **LangGraph ReAct Loop (`agent <-> tools`)** bernalar secara bertahap bersama memori sesi **SqliteSaver**. Setiap kali butuh bukti, agen memanggil salah satu dari tiga tool lalu menerima hasilnya kembali sebelum memutuskan langkah berikutnya:
   - **DuckDB SQL (`query_operational_data`)**: Kueri analitik OLAP `read_only=True` dengan batas aman 50 baris dan *self-correction* otomatis.
   - **Qdrant RAG (`search_operational_docs`)**: Pencarian hibrida (*Dense Multilingual* + *Sparse BM25* via *Reciprocal Rank Fusion*).
   - **Chart JSON (`generate_chart`)**: Spesifikasi JSON tervalidasi untuk dirender menjadi grafik interaktif Recharts.
4. **Layar User** menampilkan jawaban bahasa Indonesia, grafik interaktif, tombol sitasi ringkas `[1]`, serta panel audit **Jejak Eksekusi SQL**.

### 2. Alur Persiapan Dataset (Ingestion Flow)
1. **Sumber Dataset** berasal dari data awal (`seed_data`) maupun unggahan baru pengguna lewat menu **Data & Dokumen**.
2. **Validasi & Routing** memeriksa format berkas, batas ukuran (`<= 10 MB`), serta memisahkan jalur pemrosesan:
   - **Jalur Tabel Terstruktur (`.csv`, `.xlsx`)**: Diubah menjadi tabel kolumnar di **DuckDB**, lalu diekstrak profil kolom, rentang tanggal, dan kategorinya (*Schema Grounding*) ke prompt agen.
   - **Jalur Dokumen Teks (`.pdf`, `.docx`, `.txt`, `.md`)**: Dipotong berbasis judul (*Heading-Aware Chunking*), diubah menjadi pasangan vektor *Dense 384d + Sparse BM25* di CPU lokal oleh **FastEmbed**, lalu disimpan ke **Qdrant Local** beserta metadata sumber.
3. **Siap Dipakai AI**: Skema tabel dan indeks dokumen baru langsung aktif di ruang chat (*hot-refresh*) tanpa perlu me-restart server.

Seluruh komponen berjalan lokal tanpa Docker, dan batas antar lapisan kode dijaga otomatis oleh `scripts/check-arch.sh`.

## Instalasi

### Prasyarat

- Python 3.11 atau lebih baru
- Node.js 20 atau lebih baru dan npm
- Salah satu API key: DeepSeek atau OpenRouter

### 1. Siapkan backend

```bash
python -m venv .venv

# Windows PowerShell
.\.venv\Scripts\Activate.ps1

# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
```

Salin `.env.example` menjadi `.env`, lalu isi salah satu penyedia:

```bash
cp .env.example .env
```

```env
# DeepSeek
DEEPSEEK_API_KEY=sk-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat

# OpenRouter (opsional)
OPENROUTER_API_KEY=sk-or-xxxxxxxxxxxxxxxxxxxxxxxxxxxx
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1

# Opsional: daftar model fallback dalam format JSON array.
# Jika dikosongkan, sistem memakai tiga model gratis bawaan.
# OPENROUTER_MODELS=["model-utama:free","model-cadangan:free"]
```

Cukup isi satu penyedia. Pilihan penyedia tersedia di dropdown bawah kolom chat, dan penyedia yang belum dikonfigurasi akan dinonaktifkan. Untuk OpenRouter, sistem mencoba model utama lalu beralih otomatis ke model cadangan jika terjadi error atau rate limit.

### 2. Bangkitkan data dan dokumen contoh

```bash
python -m backend.scripts.seed_data --verify
```

Perintah ini membuat data transaksi Agustus-November 2026 dan tiga dokumen contoh di `data/raw/`. Saat backend pertama kali menerima kueri, data tersebut otomatis diindeks ke DuckDB dan Qdrant Local.

### 3. Jalankan backend

```bash
uvicorn backend.app.main:app --reload --port 8000
```

Status layanan dapat dicek di `http://localhost:8000/api/health`.

### 4. Jalankan frontend

Buka terminal kedua:

```bash
cd frontend
npm install
npm run dev
```

Buka `http://localhost:3000`.

## Pengujian

```bash
# Backend: 55 test
python -m pytest backend/tests -q

# Frontend: TypeScript, ESLint, 10 test, dan build produksi
cd frontend
npm run check
npm run lint
npm test
npm run build

# Batas arsitektur
bash scripts/check-arch.sh

# Verifikasi menyeluruh
bash ./init.sh
```

Evaluasi kualitas jawaban dapat dijalankan dengan:

```bash
# Cepat, tanpa panggilan API eksternal
python -m backend.scripts.evaluate_system --mode deterministic

# Penuh, memakai LLM sebagai penilai
python -m backend.scripts.evaluate_system --mode full
```

Hasil evaluasi terakhir:

| Metrik | Hasil |
|---|---|
| SQL valid dan ground-truth match | 100% |
| Hybrid retrieval MRR | 0.9167 (dense-only 0.8889) |
| Faithfulness | 0.997 |
| Answer completeness | 1.000 |

## Contoh pertanyaan

- "Bisa bantu tampilkan total transaksi bulan ini? Saya juga ingin tahu berapa banyak yang gagal."
- "Tolong bandingkan tren transaksi dan tingkat keberhasilan tiga bulan terakhir, sekalian tampilkan grafiknya."
- "Mengapa kegagalan bulan November naik dibanding Oktober? Tolong jelaskan per kanal, provider, dan kode error."
- "Kalau ada transaksi yang gagal karena GW_TIMEOUT_504, prosedurnya bagaimana? Apa bedanya Auto-Reversal dengan Manual Refund?"
- "Lonjakan error Virtual Account mulai tanggal berapa, apa penyebabnya, dan dokumen mana yang menjelaskannya?"

Setelah jawaban muncul, buka panel jejak SQL dan sitasi dokumen di bawah pesan untuk melihat bukti yang dipakai.
