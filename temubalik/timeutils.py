"""Normalisasi waktu terpusat: simpan UTC di database, tampilkan dalam WIB."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from temubalik.exceptions import ValidationError

UTC = timezone.utc
# WIB selalu UTC+7 tanpa daylight saving time, sehingga aman di Windows & Linux
# tanpa ketergantungan paket tzdata eksternal.
WIB = timezone(timedelta(hours=7))

UTC_FORMAT = "%Y-%m-%d %H:%M:%S"
MONTHS_ID = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
)


def utc_now() -> datetime:
    """Mengembalikan waktu UTC saat ini dengan informasi zona waktu."""
    return datetime.now(UTC)


def format_utc(dt: datetime) -> str:
    """Mengubah objek datetime menjadi string UTC 'YYYY-MM-DD HH:MM:SS'."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).strftime(UTC_FORMAT)


def utc_now_str() -> str:
    """Mengembalikan string waktu UTC saat ini siap simpan ke SQLite."""
    return format_utc(utc_now())


def parse_utc(value: str) -> datetime:
    """Membaca string UTC dari database ('YYYY-MM-DD HH:MM[:SS]' atau ISO 'T')."""
    raw = (value or "").strip()
    if not raw:
        raise ValidationError("Format waktu tidak boleh kosong.")
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError(
            "Format waktu tidak valid. Gunakan format tanggal dan jam yang benar."
        ) from exc
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def wib_input_to_utc_str(value: str) -> str:
    """Mengonversi input HTML datetime-local (WIB) menjadi string UTC database.

    Input HTML mengirim 'YYYY-MM-DDTHH:MM' tanpa zona waktu. Fungsi ini
    menafsirkannya sebagai WIB (UTC+7) lalu menormalkannya ke UTC agar
    perbandingan waktu di SQLite dan matcher selalu konsisten.
    """
    raw = (value or "").strip()
    if not raw:
        raise ValidationError("Waktu kejadian wajib diisi.")
    try:
        dt_local = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValidationError(
            "Format waktu tidak dikenali. Pilih tanggal dan jam lewat pemilih waktu."
        ) from exc

    if dt_local.tzinfo is None:
        dt_local = dt_local.replace(tzinfo=WIB)
    return format_utc(dt_local)


def utc_str_to_wib_display(value: str | None) -> str:
    """Mengonversi string UTC database menjadi teks ramah baca dalam WIB."""
    if not value:
        return "-"
    dt_wib = parse_utc(value).astimezone(WIB)
    month_name = MONTHS_ID[dt_wib.month]
    return f"{dt_wib.day} {month_name} {dt_wib.year}, {dt_wib:%H:%M} WIB"


def utc_str_to_wib_input(value: str | None) -> str:
    """Mengonversi string UTC database menjadi nilai input datetime-local (WIB)."""
    if not value:
        return ""
    dt_wib = parse_utc(value).astimezone(WIB)
    return dt_wib.strftime("%Y-%m-%dT%H:%M")
