"""Lapisan penghubung antara tabel utama TemuBalik UI dan layanan M3-M5."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from temubalik.db import transaction
from temubalik.services.matcher import _kemiripan, _normalisasi, _tanggal
from temubalik.services.verification import init_schema
from temubalik.timeutils import utc_now_str

INACTIVE_ITEM_STATUSES: frozenset[str] = frozenset({"returned", "resolved", "closed"})

CLAIM_STATUS_LABELS: dict[str, str] = {
    "PENDING": "Menunggu tinjauan penemu",
    "APPROVED": "Disetujui — siap serah terima",
    "REJECTED": "Ditolak",
    "COMPLETED": "Serah terima selesai",
}


def ensure_service_schema(conn: sqlite3.Connection) -> None:
    """Memastikan tabel service_claims dan service_handovers sudah tersedia."""
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = 'service_handovers'"
    ).fetchone()
    if row is None:
        init_schema(conn)


def item_row_to_matcher_dict(row: sqlite3.Row) -> dict[str, Any]:
    """Mengonversi baris SQLite items ke format kamus publik untuk matcher.py.

    Kolom privat (private_clue, location_detail_private) sengaja tidak disertakan
    agar mesin pencocokan tidak pernah mengakses atau membocorkan data rahasia.
    """
    status = str(row["status"])
    matcher_status = "selesai" if status in INACTIVE_ITEM_STATUSES else status
    detail_parts = [str(row["description_public"] or ""), str(row["color"] or "")]
    if row["brand"]:
        detail_parts.append(str(row["brand"]))

    return {
        "id": int(row["id"]),
        "user_id": int(row["reporter_id"]),
        "jenis_laporan": str(row["report_type"]),
        "status": matcher_status,
        "nama_barang": str(row["title"]),
        "kategori": str(row["category"]),
        "detail_barang": " ".join(part for part in detail_parts if part).strip(),
        "detail_lokasi": str(row["location_zone"]),
        "tanggal_kejadian": str(row["event_at"])[:10],
    }


def classify_similarity(score: float) -> tuple[str, str]:
    """Mengelompokkan skor kemiripan (0-100) ke label dan kelas CSS badge."""
    if score >= 75:
        return "Kemiripan kuat", "match-strong"
    if score >= 55:
        return "Kemiripan sedang", "match-possible"
    return "Kemiripan awal", "match-weak"


def build_match_reasons(
    source_dict: dict[str, Any], candidate_dict: dict[str, Any]
) -> list[str]:
    """Menyusun alasan kemiripan yang transparan berdasarkan atribut publik."""
    reasons: list[str] = []

    if _normalisasi(source_dict["kategori"]) == _normalisasi(candidate_dict["kategori"]):
        reasons.append(f"Kategori sama: {candidate_dict['kategori']}")

    if _kemiripan(source_dict["nama_barang"], candidate_dict["nama_barang"]) > 0:
        reasons.append("Kata kunci pada nama barang saling beririsan")

    if _normalisasi(source_dict["detail_lokasi"]) == _normalisasi(
        candidate_dict["detail_lokasi"]
    ):
        reasons.append(f"Area kampus sama: {candidate_dict['detail_lokasi']}")
    elif _kemiripan(source_dict["detail_lokasi"], candidate_dict["detail_lokasi"]) > 0:
        reasons.append("Area kampus berdekatan")

    if _kemiripan(source_dict["detail_barang"], candidate_dict["detail_barang"]) > 0:
        reasons.append("Deskripsi, warna, atau merek memiliki kemiripan")

    if _tanggal(source_dict["tanggal_kejadian"], candidate_dict["tanggal_kejadian"]) >= 0.5:
        reasons.append("Tanggal kejadian berdekatan (dalam rentang 3 hari)")

    if not reasons:
        reasons.append("Terdapat kemiripan parsial pada informasi umum laporan")
    return reasons


def unix_ts_to_utc_str(timestamp: int | None) -> str | None:
    """Mengubah unix timestamp integer dari service_claims/handovers menjadi UTC string."""
    if timestamp is None:
        return None
    dt = datetime.fromtimestamp(int(timestamp), tz=timezone.utc)
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def create_in_app_notification(
    conn: sqlite3.Connection,
    user_id: int,
    title: str,
    message: str,
    target_url: str | None = None,
) -> None:
    """Menyimpan notifikasi in-app ke tabel notifications jika tabel tersedia."""
    table_exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'notifications'"
    ).fetchone()
    if table_exists is None:
        return

    now_utc = utc_now_str()
    if conn.in_transaction:
        conn.execute(
            """
            INSERT INTO notifications (user_id, title, message, target_url, is_read, created_at)
            VALUES (?, ?, ?, ?, 0, ?)
            """,
            (user_id, title, message, target_url, now_utc),
        )
    else:
        with transaction(conn):
            conn.execute(
                """
                INSERT INTO notifications (
                    user_id, title, message, target_url, is_read, created_at
                )
                VALUES (?, ?, ?, ?, 0, ?)
                """,
                (user_id, title, message, target_url, now_utc),
            )
