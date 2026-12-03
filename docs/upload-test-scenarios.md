# Skenario Uji Fitur Unggah Sumber Baru

Dokumen ini berisi paket uji untuk memastikan fitur **Data & Dokumen → Unggah sumber** benar-benar
membuat chatbot menjawab berdasarkan dokumen baru, bukan hanya menampilkannya di daftar sumber.

## 1. Berkas uji

| Berkas | Format | Topik | Ukuran |
|---|---|---|---|
| `data/sample_uploads/Runbook_Rekonsiliasi_Harian_dan_Settlement.pdf` | PDF | Rekonsiliasi harian & settlement (`RUN-OPS-021`) | ± 5 KB, 2 halaman |
| `data/sample_uploads/Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx` | DOCX | Sengketa & chargeback kartu kredit (`DSP-CC-005`) | ± 38 KB |

Kedua dokumen sengaja memakai entitas yang sudah ada di aplikasi (kanal QRIS / Virtual Account /
E-Wallet / Credit Card, provider `BANK_BCA_VA`, `CC_VISA_MC`, `CC_JCB`, status `SUCCESS` /
`PENDING` / `REFUNDED` / `FAILED`, kode `GW_TIMEOUT_504`, `ISSUER_DOWN_502`, serta rujukan
`SOP-OPS-014` dan `DOC-TECH-008`), tetapi topiknya berbeda dari tiga dokumen bawaan.

## 2. Cara mengunggah

1. Jalankan backend dan frontend (lihat `README.md`).
2. Buka `http://localhost:3000`.
3. Klik tombol **Data & Dokumen** di kanan atas.
4. Pada bagian unggah, pilih salah satu berkas di atas (boleh satu per satu).
5. Tunggu notifikasi sukses. Respons API memuat `chunk_count` (Runbook = 8 chunk, Panduan = 8 chunk).
6. Buka **percakapan baru** (disarankan) lalu ajukan pertanyaan pada bagian 3.

Alternatif lewat API:

```bash
curl -X POST http://localhost:8000/api/sources/upload ^
  -F "file=@data/sample_uploads/Runbook_Rekonsiliasi_Harian_dan_Settlement.pdf"

curl -X POST http://localhost:8000/api/sources/upload ^
  -F "file=@data/sample_uploads/Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx"
```

Daftar dokumen terindeks dapat dicek di `GET http://localhost:8000/api/sources`.

> Catatan: unggah ulang dengan nama berkas yang sama bersifat idempoten. Chunk lama untuk
> `source_file` tersebut dihapus lalu diganti, sehingga tidak muncul duplikasi.

## 3. Pertanyaan dan jawaban yang diharapkan

Kriteria lulus: jawaban memuat fakta **wajib** di bawah ini dan menyertakan sitasi
`[Sumber: <berkas>, <section_title>, <page_or_part>]` yang sesuai.

### Dokumen 1 — Runbook Rekonsiliasi Harian dan Settlement (PDF)

**Q1. Pada pukul berapa batch rekonsiliasi harian berjalan dan siapa pemilik prosesnya?**

- Jawaban wajib: batch otomatis pukul **01:00 WIB** untuk data **D-1**; laporan final paling lambat
  **06:00 WIB**; pemilik proses **Tim Settlement & Rekonsiliasi**; Tim Payment Engineering hanya
  pendukung teknis melalui tiket **P2**.
- Sitasi: `Runbook_Rekonsiliasi_Harian_dan_Settlement.pdf`, `2. Jadwal dan Pemilik Proses`, `Hal. 1`.

**Q2. Berapa toleransi selisih yang boleh di-write-off otomatis dan apa tindakan jika selisihnya lebih besar?**

- Jawaban wajib: selisih sampai **Rp1.000 per transaksi** boleh di-write-off otomatis lewat jurnal
  penyesuaian harian; selisih **di atas Rp1.000** wajib tiket **P2** dengan tenggat **1x24 jam**.
  Jika akumulasi harian **> Rp25.000.000** atau **> 50 transaksi**, naik menjadi **P1** dan dilaporkan
  ke **Head of Payment Operations** pada hari yang sama.
- Sitasi: `Runbook_Rekonsiliasi_Harian_dan_Settlement.pdf`, `6. Ambang Toleransi dan Eskalasi Selisih`, `Hal. 1`.

**Q3. Apa format nama berkas rekonsiliasi harian dan berapa lama berkas asli disimpan?**

- Jawaban wajib: pola nama **`RCN-YYYYMMDD-<PROVIDER>.csv`** (contoh
  `RCN-20261127-BANK_BCA_VA.csv`); kolom wajib `transaction_id`, `amount_idr`, `status_provider`,
  `settlement_date`, `provider_reference`; berkas asli disimpan **90 hari kalender**, ringkasan
  selisih **1 tahun**.
- Sitasi: `Runbook_Rekonsiliasi_Harian_dan_Settlement.pdf`, `3. Format dan Retensi Berkas Rekonsiliasi`, `Hal. 1`.

**Q4. Bagaimana penanganan transaksi PENDING dan REFUNDED saat rekonsiliasi?**

- Jawaban wajib: `PENDING` dicek ulang pada **H+1**; jika tetap PENDING setelah **2x24 jam** masuk
  antrean penelusuran manual; `REFUNDED` harus punya pasangan reversal dengan `transaction_id` dan
  nominal sama; refund tanpa pasangan reversal = **suspect debit** dan diproses **Auto-Reversal**
  sesuai `SOP-OPS-014 Bagian 3.2`, SLA **1x24 jam**.
- Sitasi: `Runbook_Rekonsiliasi_Harian_dan_Settlement.pdf`, `5. Penanganan Transaksi PENDING dan REFUNDED`, `Hal. 1`.

### Dokumen 2 — Panduan Sengketa dan Chargeback Kartu Kredit (DOCX)

**Q5. Berapa batas waktu pengajuan chargeback untuk Visa/Mastercard dan JCB?**

- Jawaban wajib: **120 hari kalender** untuk **Visa/Mastercard (`CC_VISA_MC`)** dan **180 hari
  kalender** untuk **JCB (`CC_JCB`)**, dihitung sejak tanggal transaksi; pengajuan lewat batas
  ditolak dan dicatat sebagai **late dispute**.
- Sitasi: `Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx`, `4. Batas Waktu Pengajuan per Skema Kartu`, `Bagian 5`.

**Q6. Berapa hari merchant harus mengirim bukti chargeback dan apa konsekuensinya jika terlambat?**

- Jawaban wajib: **7 hari kerja**; bukti meliputi invoice, proof of delivery, screenshot halaman
  pembayaran, dan log **3-D Secure**; terlambat berarti **auto-loss** (diputus untuk issuer).
- Sitasi: `Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx`, `5. Kewajiban Bukti Merchant dan Tenggat Respons`, `Bagian 6`.

**Q7. Sengketa dengan nilai berapa yang harus dieskalasi ke Tim Risk & Compliance, dan berapa biaya per kasus?**

- Jawaban wajib: nilai **di atas Rp10.000.000** dieskalasi ke **Tim Risk & Compliance** pada hari
  yang sama; biaya administrasi **Rp150.000 per kasus** dibebankan ke merchant; SLA penyelesaian
  **45 hari kerja** (Visa/Mastercard) dan **60 hari kerja** (JCB); jam operasional **08:00–17:00 WIB**.
- Sitasi: `Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx`, `7. Eskalasi, Biaya, dan SLA Penyelesaian`, `Bagian 8`.

**Q8. Apa saja kode alasan sengketa internal dan bukti khusus untuk kode CB-02 dan CB-03?**

- Jawaban wajib: **CB-01** barang/jasa tidak diterima; **CB-02** transaksi tidak diakui/fraud
  (wajib log **3-D Secure** dan autentikasi); **CB-03** double charge/duplikasi (dicocokkan dengan
  `transaction_id` dan `provider_reference`); **CB-04** nominal/mata uang tidak sesuai.
- Sitasi: `Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx`, `3. Kode Alasan Sengketa Internal`, `Bagian 4`.

**Q9. Apakah panduan ini berlaku untuk transaksi kartu kredit yang gagal karena `ISSUER_DOWN_502`?**

- Jawaban wajib: **ya**, jika kegagalan tersebut menimbulkan **double charge**; panduan hanya
  berlaku untuk kanal **Credit Card** (`CC_VISA_MC`, `CC_JCB`) dan tidak berlaku untuk QRIS,
  Virtual Account, atau E-Wallet.
- Sitasi: `Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx`, `1. Ruang Lingkup`, `Bagian 2`.

### Skenario lintas sumber (dokumen baru + data DuckDB)

**Q10. Berapa transaksi kartu kredit November 2026 yang gagal karena `ISSUER_DOWN_502`, dan berapa lama merchant harus mengirim bukti jika nasabah mengajukan chargeback?**

- Jawaban wajib: **3 transaksi** (`CC_VISA_MC` = 2, `CC_JCB` = 1) dari data DuckDB; tenggat bukti
  **7 hari kerja** dari panduan chargeback.
- Referensi SQL:

```sql
SELECT provider, COUNT(*) AS jumlah
FROM transactions
WHERE channel = 'Credit Card'
  AND status = 'FAILED'
  AND error_code = 'ISSUER_DOWN_502'
  AND tx_date BETWEEN DATE '2026-11-01' AND DATE '2026-11-30'
GROUP BY provider
ORDER BY provider;
```

- Sitasi dokumen: `Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx`, `5. Kewajiban Bukti Merchant dan Tenggat Respons`, `Bagian 6`.

**Q11. Berapa transaksi kartu kredit yang berstatus REFUNDED pada November 2026, dan berapa lama issuer dapat memberikan provisional credit?**

- Jawaban wajib: **4 transaksi** (seluruhnya `CC_VISA_MC`, error `ISSUER_DOWN_502`); provisional
  credit paling lambat **3 hari kerja**; liability shift berlaku jika transaksi terautentikasi
  **3-D Secure** dan merchant dapat membuktikannya.
- Referensi SQL:

```sql
SELECT COUNT(*) AS jumlah
FROM transactions
WHERE channel = 'Credit Card'
  AND status = 'REFUNDED'
  AND tx_date BETWEEN DATE '2026-11-01' AND DATE '2026-11-30';
```

- Sitasi dokumen: `Panduan_Sengketa_dan_Chargeback_Kartu_Kredit.docx`, `6. Provisional Credit dan Liability Shift`, `Bagian 7`.

## 4. Bukti verifikasi yang sudah dijalankan

Pengujian dilakukan pada 2026-12-03 memakai store Qdrant sementara, sehingga Qdrant asli aplikasi
tidak berubah dan fitur unggah tetap bisa Anda uji sendiri.

- **Retrieval hybrid (dense + BM25 RRF), 5 dokumen terindeks (3 lama + 2 baru): 6/6 pertanyaan
  dokumen menemukan sumber yang benar di peringkat 1.**
- **End-to-end agen DeepSeek (`deepseek-chat`): 2/2 jawaban benar dan menyertakan sitasi persis**
  (`Runbook...pdf` bagian 2 dan 6; `Panduan...docx` bagian 4, 5, 6, dan 7).

## 5. Jika hasilnya tidak sesuai

1. Pastikan unggahan sukses: `GET /api/sources` harus memuat nama berkas baru beserta `chunk_count`.
2. Pastikan backend tidak perlu restart. `POST /api/sources/upload` memanggil `refresh_agent_if_ready()`
   sehingga daftar dokumen di system prompt ikut diperbarui.
3. Gunakan percakapan baru agar jawaban tidak terpengaruh memori thread lama.
4. Jika agen menjawab dari dokumen lama, ulangi pertanyaan dengan kata kunci khas dokumen baru
   (misalnya `RCN-YYYYMMDD`, `01:00 WIB`, `CB-02`, `120 hari kalender`).
