"""Agregasi statistik kampus dari tabel items tanpa mengekspos data pribadi."""

from __future__ import annotations

import sqlite3
from typing import Any


def get_campus_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    """Hitung statistik laporan dan urutan zona kehilangan sepanjang waktu.

    Satu query agregasi menghasilkan snapshot yang konsisten. Hanya laporan
    found dengan status returned dihitung sebagai barang dikembalikan, sesuai
    alur konfirmasi serah terima. Zona rawan dihitung dari laporan lost,
    termasuk laporan yang sudah selesai, untuk menggambarkan frekuensi historis.
    Persentase bernilai 0.0 jika belum ada laporan found.
    """
    rows = conn.execute(
        """
        SELECT report_type, location_zone,
               COUNT(*) AS total,
               SUM(CASE WHEN status = 'returned' THEN 1 ELSE 0 END) AS returned
        FROM items
        GROUP BY report_type, location_zone
        """
    ).fetchall()

    lost_total = found_total = returned_total = 0
    zones = []
    for report_type, zone, total, returned in rows:
        if report_type == "lost":
            lost_total += total
            zones.append({"zone": zone, "lost_count": total})
        elif report_type == "found":
            found_total += total
            returned_total += returned

    # Urutan alfabet membuat hasil stabil jika beberapa zona memiliki jumlah sama.
    zones.sort(key=lambda row: (-row["lost_count"], row["zone"]))
    return_rate = round(returned_total / found_total * 100, 2) if found_total else 0.0
    return {
        "total_reports": lost_total + found_total,
        "lost_total": lost_total,
        "found_total": found_total,
        "returned_total": returned_total,
        "return_rate": return_rate,
        "zones": zones,
    }
