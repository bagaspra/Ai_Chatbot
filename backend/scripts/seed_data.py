"""Deterministic seeder for Payment Gateway operational data and Bahasa Indonesia documents.

Generates:
  - data/raw/transactions.csv (4 months: Aug–Nov 2026, ~15,200 rows with planted anomaly)
  - data/raw/monthly_kpi_summary.xlsx (Monthly & Channel KPI workbook derived from transactions)
  - data/raw/docs/SOP_Penanganan_Transaksi_Gagal.pdf
  - data/raw/docs/Kamus_Kode_Error_dan_SLA_Kanal.docx
  - data/raw/docs/Laporan_Insiden_Operasional_Gateway.txt

Usage:
  python -m backend.scripts.seed_data
  python -m backend.scripts.seed_data --verify
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import random
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from docx import Document as DocxDocument
from openpyxl import Workbook
from pypdf import PdfReader
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

SEED_VALUE = 20261201
DEFAULT_OUTPUT_DIR = Path("data/raw")

INCIDENT_START = dt.date(2026, 11, 12)
INCIDENT_END = dt.date(2026, 11, 26)

CHANNELS = ["QRIS", "Virtual Account", "E-Wallet", "Credit Card"]
CHANNEL_WEIGHTS = [0.38, 0.28, 0.22, 0.12]

PROVIDERS_BY_CHANNEL: dict[str, tuple[list[str], list[float]]] = {
    "QRIS": (["QRIS_NAT_A", "QRIS_NAT_B"], [0.60, 0.40]),
    "Virtual Account": (["BANK_BCA_VA", "BANK_MANDIRI_VA", "BANK_BNI_VA"], [0.52, 0.28, 0.20]),
    "E-Wallet": (["EWALLET_GOPAY", "EWALLET_OVO", "EWALLET_DANA"], [0.42, 0.30, 0.28]),
    "Credit Card": (["CC_VISA_MC", "CC_JCB"], [0.78, 0.22]),
}

CATEGORIES = [
    "Retail & E-Commerce",
    "Bill Payment",
    "Top-Up & Digital",
    "Travel & Ticketing",
]

AMOUNT_RANGES: dict[str, tuple[int, int]] = {
    "QRIS": (15_000, 280_000),
    "Virtual Account": (150_000, 3_500_000),
    "E-Wallet": (20_000, 550_000),
    "Credit Card": (200_000, 5_000_000),
}

MONTHLY_VOLUMES: list[tuple[int, int, int]] = [
    (2026, 8, 3500),
    (2026, 9, 3700),
    (2026, 10, 3900),
    (2026, 11, 4100),
]

TRANSACTION_COLUMNS = [
    "transaction_id",
    "created_at",
    "tx_date",
    "channel",
    "category",
    "provider",
    "amount_idr",
    "status",
    "error_code",
    "latency_ms",
]


@dataclass(frozen=True)
class SeedResult:
    """Summary of generated artifacts and key sanity metrics."""

    transactions_csv: Path
    summary_xlsx: Path
    sop_pdf: Path
    error_docx: Path
    incident_txt: Path
    total_rows: int
    oct_failure_rate: float
    nov_failure_rate: float
    nov_va_failure_rate: float


def _category_weights_for_month(month: int) -> list[float]:
    """Return realistic category weights with Top-Up growth and Travel dip in Nov."""
    if month == 8:
        return [0.36, 0.27, 0.19, 0.18]
    if month == 9:
        return [0.36, 0.27, 0.21, 0.16]
    if month == 10:
        return [0.35, 0.27, 0.23, 0.15]
    return [0.34, 0.28, 0.27, 0.11]


def _days_in_month(year: int, month: int) -> int:
    next_month = dt.date(year + (1 if month == 12 else 0), (month % 12) + 1, 1)
    return (next_month - dt.date(year, month, 1)).days


def _pick_status_and_error(
    rng: random.Random,
    tx_date: dt.date,
    channel: str,
    category: str,
    provider: str,
) -> tuple[str, str, int]:
    """Determine transaction status, error_code, and latency_ms with planted Nov incident."""
    in_incident_window = INCIDENT_START <= tx_date <= INCIDENT_END

    # Planted incident: BANK_BCA_VA Virtual Account failure spike (especially Bill Payment)
    if in_incident_window and channel == "Virtual Account" and provider == "BANK_BCA_VA":
        fail_prob = 0.72 if category == "Bill Payment" else 0.52
        roll = rng.random()
        if roll < fail_prob:
            error_code = rng.choices(
                ["GW_TIMEOUT_504", "RATE_LIMIT_429", "ISSUER_DOWN_502"],
                weights=[0.74, 0.18, 0.08],
                k=1,
            )[0]
            latency = (
                rng.randint(9_000, 15_000)
                if error_code == "GW_TIMEOUT_504"
                else rng.randint(2_200, 5_500)
            )
            return "FAILED", error_code, latency
        if roll < fail_prob + 0.04:
            return "REFUNDED", "GW_TIMEOUT_504", rng.randint(6_000, 10_500)
        if roll < fail_prob + 0.06:
            return "PENDING", "", rng.randint(2_000, 4_500)
        return "SUCCESS", "", rng.randint(650, 2_100)

    # Normal baseline across all other channels, providers, and dates
    base_fail = {
        "QRIS": 0.028,
        "Virtual Account": 0.036,
        "E-Wallet": 0.038,
        "Credit Card": 0.052,
    }[channel]

    roll = rng.random()
    if roll < base_fail:
        error_code = rng.choices(
            [
                "INSUFFICIENT_BALANCE",
                "INVALID_PIN",
                "ISSUER_DOWN_502",
                "GW_TIMEOUT_504",
                "RATE_LIMIT_429",
            ],
            weights=[0.38, 0.27, 0.16, 0.12, 0.07],
            k=1,
        )[0]
        latency = (
            rng.randint(5_000, 9_500)
            if error_code == "GW_TIMEOUT_504"
            else rng.randint(250, 1_400)
        )
        return "FAILED", error_code, latency
    if roll < base_fail + 0.011:
        return "PENDING", "", rng.randint(400, 1_600)
    if roll < base_fail + 0.021:
        return "REFUNDED", "ISSUER_DOWN_502", rng.randint(350, 1_200)
    return "SUCCESS", "", rng.randint(140, 880)


def generate_transactions(seed: int = SEED_VALUE) -> list[dict[str, object]]:
    """Deterministically generate 4 months of Payment Gateway operational transactions."""
    rng = random.Random(seed)
    rows: list[dict[str, object]] = []

    for year, month, volume in MONTHLY_VOLUMES:
        num_days = _days_in_month(year, month)
        cat_weights = _category_weights_for_month(month)
        daily_seq: dict[dt.date, int] = defaultdict(int)

        month_dates = sorted(
            dt.date(year, month, rng.randint(1, num_days)) for _ in range(volume)
        )

        for tx_date in month_dates:
            daily_seq[tx_date] += 1
            hour = rng.choices(
                list(range(24)),
                weights=[
                    1, 1, 1, 1, 1, 2, 4, 6, 9, 11, 12, 12,
                    11, 10, 10, 10, 11, 12, 11, 10, 8, 6, 4, 2,
                ],
                k=1,
            )[0]
            minute = rng.randint(0, 59)
            second = rng.randint(0, 59)
            created_at = dt.datetime(
                tx_date.year, tx_date.month, tx_date.day, hour, minute, second
            )

            channel = rng.choices(CHANNELS, weights=CHANNEL_WEIGHTS, k=1)[0]
            providers, prov_weights = PROVIDERS_BY_CHANNEL[channel]
            provider = rng.choices(providers, weights=prov_weights, k=1)[0]
            category = rng.choices(CATEGORIES, weights=cat_weights, k=1)[0]

            low_amt, high_amt = AMOUNT_RANGES[channel]
            amount_idr = rng.randint(low_amt // 1000, high_amt // 1000) * 1000

            status, error_code, latency_ms = _pick_status_and_error(
                rng, tx_date, channel, category, provider
            )

            tx_id = f"TX-{tx_date.strftime('%Y%m%d')}-{daily_seq[tx_date]:05d}"
            rows.append(
                {
                    "transaction_id": tx_id,
                    "created_at": created_at.strftime("%Y-%m-%d %H:%M:%S"),
                    "tx_date": tx_date.strftime("%Y-%m-%d"),
                    "channel": channel,
                    "category": category,
                    "provider": provider,
                    "amount_idr": amount_idr,
                    "status": status,
                    "error_code": error_code,
                    "latency_ms": latency_ms,
                }
            )

    return rows


def write_transactions_csv(rows: list[dict[str, object]], csv_path: Path) -> None:
    """Write transaction rows to UTF-8 CSV."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=TRANSACTION_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def write_kpi_summary_xlsx(rows: list[dict[str, object]], xlsx_path: Path) -> None:
    """Write aggregated monthly and channel KPI summaries to an Excel workbook."""
    xlsx_path.parent.mkdir(parents=True, exist_ok=True)
    wb = Workbook()

    ws_monthly = wb.active
    assert ws_monthly is not None
    ws_monthly.title = "Monthly_Summary"
    ws_monthly.append(
        [
            "month",
            "total_transactions",
            "success_count",
            "failed_count",
            "success_rate_pct",
            "failure_rate_pct",
            "total_volume_idr",
        ]
    )

    by_month: dict[str, list[dict[str, object]]] = defaultdict(list)
    by_month_channel: dict[tuple[str, str], list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        month_key = str(row["tx_date"])[:7]
        by_month[month_key].append(row)
        by_month_channel[(month_key, str(row["channel"]))].append(row)

    for month_key in sorted(by_month):
        items = by_month[month_key]
        total = len(items)
        success = sum(1 for r in items if r["status"] == "SUCCESS")
        failed = sum(1 for r in items if r["status"] == "FAILED")
        vol = sum(int(r["amount_idr"]) for r in items)
        ws_monthly.append(
            [
                month_key,
                total,
                success,
                failed,
                round(success / total * 100, 2),
                round(failed / total * 100, 2),
                vol,
            ]
        )

    ws_channel = wb.create_sheet(title="Channel_Breakdown")
    ws_channel.append(
        [
            "month",
            "channel",
            "total_transactions",
            "failed_count",
            "failure_rate_pct",
            "avg_latency_ms",
        ]
    )
    for month_key, channel in sorted(by_month_channel):
        items = by_month_channel[(month_key, channel)]
        total = len(items)
        failed = sum(1 for r in items if r["status"] == "FAILED")
        avg_lat = round(sum(int(r["latency_ms"]) for r in items) / total, 1)
        ws_channel.append(
            [month_key, channel, total, failed, round(failed / total * 100, 2), avg_lat]
        )

    wb.save(xlsx_path)


def write_sop_pdf(pdf_path: Path) -> None:
    """Generate Bahasa Indonesia SOP document in PDF format using ReportLab."""
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=A4,
        leftMargin=20 * mm,
        rightMargin=20 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title="SOP Penanganan Transaksi Gagal",
        author="Divisi Operasional Pembayaran",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "DocTitle", parent=styles["Title"], fontSize=16, spaceAfter=10
    )
    h2_style = ParagraphStyle(
        "SectionH2", parent=styles["Heading2"], fontSize=12, spaceBefore=10, spaceAfter=4
    )
    h3_style = ParagraphStyle(
        "SectionH3", parent=styles["Heading3"], fontSize=10.5, spaceBefore=8, spaceAfter=3
    )
    body_style = ParagraphStyle(
        "Body", parent=styles["BodyText"], fontSize=10, leading=14, spaceAfter=6
    )

    sections: list[tuple[str, str]] = [
        (
            "1. Tujuan dan Ruang Lingkup",
            "Standar Operasional Prosedur (SOP-OPS-014) ini mengatur langkah baku bagi Tim "
            "Operasional, Customer Support, dan Payment Engineering dalam menangani transaksi "
            "pembayaran digital yang berstatus FAILED, PENDING, atau REFUNDED di seluruh kanal "
            "(QRIS, Virtual Account, E-Wallet, dan Credit Card).",
        ),
        (
            "2. Klasifikasi Penyebab Umum Kegagalan Transaksi",
            "Berdasarkan analisis operasional, penyebab umum kegagalan transaksi terbagi menjadi "
            "empat kategori utama: (a) Kegagalan Sisi Nasabah seperti saldo tidak cukup "
            "(INSUFFICIENT_BALANCE) dan kesalahan PIN/OTP (INVALID_PIN); (b) Kegagalan Timeout "
            "Gateway (GW_TIMEOUT_504) akibat keterlambatan respons switching atau kejenuhan "
            "connection pool; (c) Gangguan Bank Penerbit / Acquirer (ISSUER_DOWN_502); serta "
            "(d) Pembatasan Trafik (RATE_LIMIT_429) saat lonjakan transaksi melebihi kuota TPS.",
        ),
        (
            "3.1 Prosedur Penanganan Kegagalan Sisi Nasabah (INSUFFICIENT_BALANCE & INVALID_PIN)",
            "Langkah penanganan: (1) Sistem mengirim notifikasi kegagalan instan kepada pengguna "
            "disertai alasan spesifik; (2) Tidak diperlukan eskalasi ke Tim Engineering L2 atau "
            "rekonsiliasi dana karena dana nasabah tidak terdebit; (3) Untuk INVALID_PIN sebanyak "
            "3 kali berturut-turut, sistem memblokir sementara sesi selama 15 menit demi keamanan.",
        ),
        (
            "3.2 Prosedur Penanganan Kegagalan Timeout Gateway (GW_TIMEOUT_504)",
            "Langkah penanganan: (1) Tim Operasional memverifikasi status settlement dan suspect "
            "debit melalui laporan rekonsiliasi T+0; (2) Jika dana nasabah terdebit namun status "
            "merchant FAILED, jalankan mekanisme Auto-Reversal dengan SLA maksimal 1x24 jam; "
            "(3) Apabila tingkat kegagalan (failure rate) pada suatu kanal melebihi ambang batas "
            "8% atau latensi rata-rata menembus 5.000 ms, Tim Operasional WAJIB membuka tiket "
            "insiden Prioritas 1 (P1) ke Tim Payment Infrastructure & Switching dalam waktu "
            "maksimal 15 menit serta meninjau pembaruan konfigurasi rilis gateway terakhir.",
        ),
        (
            "3.3 Prosedur Penanganan Gangguan Bank Penerbit (ISSUER_DOWN_502)",
            "Langkah penanganan: (1) Konfirmasi status gangguan melalui kanal komunikasi resmi "
            "bank mitra/acquirer; (2) Aktifkan banner pemberitahuan pemeliharaan di aplikasi "
            "agar pengguna beralih ke kanal pembayaran alternatif seperti QRIS atau E-Wallet; "
            "(3) Lakukan rekonsiliasi manual H+1 untuk seluruh transaksi berstatus PENDING.",
        ),
        (
            "3.4 Prosedur Penanganan Pembatasan Trafik (RATE_LIMIT_429)",
            "Langkah penanganan: (1) Aktifkan mekanisme exponential backoff dan circuit breaker "
            "agar retry storm tidak memperparah antrean gateway; (2) Koordinasikan penambahan "
            "kuota sementara (TPS burst) kepada provider mitra jika lonjakan disebabkan kampanye.",
        ),
        (
            "4. Perbedaan Prosedur Auto-Reversal dan Manual Refund",
            "Auto-Reversal berlaku otomatis untuk transaksi FAILED akibat GW_TIMEOUT_504 yang "
            "terdeteksi suspect debit pada rekonsiliasi T+0 dengan target SLA 1x24 jam kalender. "
            "Manual Refund berlaku untuk transaksi yang terlanjur settled namun dibatalkan atau "
            "terdampak ISSUER_DOWN_502, membutuhkan persetujuan Supervisor Operasional serta bukti "
            "mutasi bank, dengan target SLA maksimal 3x24 jam hari kerja.",
        ),
    ]

    story = [
        Paragraph("SOP PENANGANAN TRANSAKSI GAGAL (SOP-OPS-014)", title_style),
        Paragraph(
            "Berlaku Efektif: Januari 2026 | Pemilik Dokumen: Divisi Payment Operations",
            body_style,
        ),
        Spacer(1, 6),
    ]
    for heading, body in sections:
        style = h3_style if heading.startswith("3.") else h2_style
        story.append(Paragraph(heading, style))
        story.append(Paragraph(body, body_style))

    doc.build(story)


def write_error_dictionary_docx(docx_path: Path) -> None:
    """Generate Bahasa Indonesia Error Code Dictionary & Channel SLA in DOCX format."""
    docx_path.parent.mkdir(parents=True, exist_ok=True)
    document = DocxDocument()
    document.add_heading("Kamus Kode Error dan SLA Kanal Pembayaran", level=1)
    document.add_paragraph(
        "Dokumen Referensi Teknis (DOC-TECH-008) untuk identifikasi kode error transaksi, "
        "dampak operasional, dan target Service Level Agreement (SLA) setiap kanal."
    )

    document.add_heading("1. Kamus Kode Error Transaksi", level=2)
    error_entries = [
        (
            "GW_TIMEOUT_504 — Gateway Timeout",
            "Penyebab: Koneksi ke switching atau adapter bank mitra melewati batas waktu 8.000 ms, "
            "umumnya dipicu kejenuhan connection pool atau degradasi jaringan gateway. "
            "Risiko Suspect Debit: TINGGI. Tindakan: Jalankan pengecekan status T+0, aktifkan "
            "Auto-Reversal (SLA 1x24 jam), dan eskalasi insiden P1 bila failure rate > 8%.",
        ),
        (
            "ISSUER_DOWN_502 — Bad Gateway / Bank Penerbit Tidak Merespons",
            "Penyebab: Server inti (core banking) atau layanan otorisasi pihak bank penerbit "
            "mengalami downtime atau pemeliharaan tidak terjadwal. Risiko Suspect Debit: SEDANG. "
            "Tindakan: Arahkan nasabah ke kanal lain dan lakukan rekonsiliasi manual H+1.",
        ),
        (
            "RATE_LIMIT_429 — Too Many Requests",
            "Penyebab: Volume permintaan melebihi batas transaksi per detik (TPS) pada adapter "
            "mitra, sering muncul sebagai efek sekunder dari retry storm saat terjadi timeout. "
            "Risiko Suspect Debit: RENDAH. Tindakan: Terapkan circuit breaker dan backoff.",
        ),
        (
            "INSUFFICIENT_BALANCE — Saldo Tidak Mencukupi",
            "Penyebab: Dana pada rekening atau dompet digital nasabah tidak cukup untuk nilai "
            "transaksi. Risiko Suspect Debit: TIDAK ADA. Tindakan: Informasikan nasabah untuk "
            "melakukan top-up saldo; tidak perlu eskalasi operasional.",
        ),
        (
            "INVALID_PIN — Otentikasi PIN atau OTP Tidak Valid",
            "Penyebab: Nasabah memasukkan PIN/OTP yang salah atau kedaluwarsa. Risiko Suspect "
            "Debit: TIDAK ADA. Tindakan: Izinkan ulang maksimal 3 kali; kunci sesi 15 menit "
            "bila melebihi batas percobaan.",
        ),
    ]
    for title, desc in error_entries:
        document.add_heading(title, level=3)
        document.add_paragraph(desc)

    document.add_heading("2. Target SLA Keberhasilan dan Latensi per Kanal", level=2)
    sla_items = [
        "QRIS: Target Success Rate >= 96,0%, Latensi rata-rata < 1.000 ms.",
        "Virtual Account (BANK_BCA_VA, BANK_MANDIRI_VA, BANK_BNI_VA): Target Success Rate >= 95,0%, Latensi rata-rata < 1.500 ms.",
        "E-Wallet (GoPay, OVO, DANA): Target Success Rate >= 95,0%, Latensi rata-rata < 1.200 ms.",
        "Credit Card (Visa/Mastercard, JCB): Target Success Rate >= 93,0%, Latensi rata-rata < 2.000 ms.",
        "Ambang Batas Eskalasi P1: Apabila tingkat kegagalan suatu kanal melebihi 8,0% secara konsisten atau melonjak lebih dari 2x baseline bulan sebelumnya.",
    ]
    for item in sla_items:
        document.add_paragraph(item, style="List Bullet")

    document.save(str(docx_path))


def write_incident_report_txt(txt_path: Path) -> None:
    """Generate Bahasa Indonesia Gateway Operational Incident Post-Mortem in TXT format."""
    txt_path.parent.mkdir(parents=True, exist_ok=True)
    content = """# Laporan Insiden Operasional Gateway (INC-2026-1112)

## 1. Ringkasan Eksekutif Insiden
Pada periode 12 November 2026 hingga 26 November 2026, terjadi lonjakan signifikan tingkat
kegagalan transaksi (failure rate) pada kanal Virtual Account, khususnya pada provider mitra
BANK_BCA_VA dan kategori transaksi Bill Payment. Insiden ini menurunkan tingkat keberhasilan
transaksi perusahaan secara keseluruhan pada bulan November 2026 dibandingkan bulan Oktober 2026.

## 2. Kronologi dan Waktu Kejadian
- 12 November 2026 (08:00 WIB): Rilis pembaruan routing gateway versi GW-REL-2026.11.12
  diterapkan ke klaster produksi untuk adapter Virtual Account BANK_BCA_VA.
- 12 November 2026 (09:15 WIB): Monitoring mencatat lonjakan kode error GW_TIMEOUT_504 disertai
  peningkatan latensi rata-rata melampaui 9.000 ms pada kanal Virtual Account.
- 14 November 2026 – 25 November 2026: Kegagalan terkonsentrasi pada kategori Bill Payment
  melalui BANK_BCA_VA; mekanisme retry otomatis yang agresif turut memicu error sekunder
  RATE_LIMIT_429 pada jam sibuk (09:00–18:00 WIB).
- 26 November 2026 (22:30 WIB): Tim Payment Engineering mengidentifikasi bug kebocoran koneksi
  pada parameter max_pool_connections adapter BANK_BCA_VA di rilis GW-REL-2026.11.12.
- 27 November 2026 (00:10 WIB): Hotfix GW-HF-2026.11.27 diterapkan; tingkat kegagalan Virtual
  Account kembali normal di bawah 4% sejak 27 November 2026 hingga akhir bulan.

## 3. Analisis Akar Masalah (Root Cause Analysis)
1. Penyebab Utama: Konfigurasi max_pool_connections pada rilis GW-REL-2026.11.12 secara tidak
   sengaja turun dari 200 menjadi 25 koneksi untuk adapter BANK_BCA_VA, menyebabkan antrean
   permintaan dan error GW_TIMEOUT_504 terutama pada transaksi Bill Payment bernilai besar.
2. Faktor Penguat: Tidak aktifnya circuit breaker pada layanan retry menyebabkan retry storm
   yang memunculkan kode error sekunder RATE_LIMIT_429.

## 4. Tindakan Mitigasi dan Kepatuhan SOP
- Seluruh transaksi GW_TIMEOUT_504 yang terindikasi suspect debit diproses sesuai SOP-OPS-014
  Bagian 3.2 melalui mekanisme Auto-Reversal dalam SLA 1x24 jam.
- Penambahan alert otomatis apabila failure rate kanal melampaui 8% selama 15 menit berturut-turut.
"""
    txt_path.write_text(content.strip() + "\n", encoding="utf-8")


def run_seed(output_dir: Path = DEFAULT_OUTPUT_DIR, seed: int = SEED_VALUE) -> SeedResult:
    """Execute deterministic seeding of all structured datasets and operational documents."""
    rows = generate_transactions(seed=seed)

    csv_path = output_dir / "transactions.csv"
    xlsx_path = output_dir / "monthly_kpi_summary.xlsx"
    docs_dir = output_dir / "docs"
    sop_pdf = docs_dir / "SOP_Penanganan_Transaksi_Gagal.pdf"
    error_docx = docs_dir / "Kamus_Kode_Error_dan_SLA_Kanal.docx"
    incident_txt = docs_dir / "Laporan_Insiden_Operasional_Gateway.txt"

    write_transactions_csv(rows, csv_path)
    write_kpi_summary_xlsx(rows, xlsx_path)
    write_sop_pdf(sop_pdf)
    write_error_dictionary_docx(error_docx)
    write_incident_report_txt(incident_txt)

    oct_rows = [r for r in rows if str(r["tx_date"]).startswith("2026-10")]
    nov_rows = [r for r in rows if str(r["tx_date"]).startswith("2026-11")]
    nov_va_rows = [r for r in nov_rows if r["channel"] == "Virtual Account"]

    oct_fail = sum(1 for r in oct_rows if r["status"] == "FAILED") / len(oct_rows)
    nov_fail = sum(1 for r in nov_rows if r["status"] == "FAILED") / len(nov_rows)
    nov_va_fail = sum(1 for r in nov_va_rows if r["status"] == "FAILED") / len(nov_va_rows)

    return SeedResult(
        transactions_csv=csv_path,
        summary_xlsx=xlsx_path,
        sop_pdf=sop_pdf,
        error_docx=error_docx,
        incident_txt=incident_txt,
        total_rows=len(rows),
        oct_failure_rate=round(oct_fail * 100, 2),
        nov_failure_rate=round(nov_fail * 100, 2),
        nov_va_failure_rate=round(nov_va_fail * 100, 2),
    )


def verify_seed_outputs(result: SeedResult) -> None:
    """Verify generated CSV, XLSX, PDF, DOCX, and TXT files are non-empty and readable."""
    for path in (
        result.transactions_csv,
        result.summary_xlsx,
        result.sop_pdf,
        result.error_docx,
        result.incident_txt,
    ):
        if not path.is_file() or path.stat().st_size == 0:
            raise RuntimeError(f"Seed artifact missing or empty: {path}")

    pdf_text = "\n".join(p.extract_text() or "" for p in PdfReader(str(result.sop_pdf)).pages)
    if "GW_TIMEOUT_504" not in pdf_text or "Auto-Reversal" not in pdf_text:
        raise RuntimeError("Generated SOP PDF failed text readability check.")

    docx_text = "\n".join(p.text for p in DocxDocument(str(result.error_docx)).paragraphs)
    if "GW_TIMEOUT_504" not in docx_text or "Virtual Account" not in docx_text:
        raise RuntimeError("Generated Error Dictionary DOCX failed text readability check.")

    txt_text = result.incident_txt.read_text(encoding="utf-8")
    if "INC-2026-1112" not in txt_text or "BANK_BCA_VA" not in txt_text:
        raise RuntimeError("Generated Incident Report TXT failed content check.")

    if result.nov_failure_rate <= result.oct_failure_rate + 3.0:
        raise RuntimeError(
            f"Planted Nov failure anomaly too weak: oct={result.oct_failure_rate}%, "
            f"nov={result.nov_failure_rate}%"
        )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed deterministic operational transaction datasets and Bahasa Indonesia docs."
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Target directory for raw seeded datasets and documents (default: data/raw).",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Validate generated CSV, XLSX, PDF, DOCX, and TXT integrity after seeding.",
    )
    args = parser.parse_args()

    result = run_seed(output_dir=args.output_dir)
    if args.verify:
        verify_seed_outputs(result)

    print(
        f"Seeded {result.total_rows} transactions to {result.transactions_csv} "
        f"(Oct fail={result.oct_failure_rate}%, Nov fail={result.nov_failure_rate}%, "
        f"Nov VA fail={result.nov_va_failure_rate}%)."
    )
    print(
        f"Generated operational docs: {result.sop_pdf.name}, "
        f"{result.error_docx.name}, {result.incident_txt.name}."
    )


if __name__ == "__main__":
    main()
