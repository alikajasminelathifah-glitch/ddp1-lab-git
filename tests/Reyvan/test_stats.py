"""Pengujian query statistik, edge case, dan endpoint /stats."""

import sqlite3
from pathlib import Path

import pytest

from temubalik.services.stats import get_campus_stats


def add_report(conn, report_type, zone, status="active"):
    """Simpan laporan dummy dengan kolom wajib sesuai schema.sql."""
    conn.execute(
        """
        INSERT OR IGNORE INTO users (id, name, email, password_hash, created_at)
        VALUES (1, 'Test User', 'stats@example.test', 'unused', '2026-12-09T00:00:00Z')
        """
    )
    conn.execute(
        """
        INSERT INTO items (reporter_id, report_type, title, category, color,
            description_public, private_clue, location_zone,
            location_detail_private, event_at, status, created_at)
        VALUES (1, ?, 'Dummy', 'Elektronik', 'Hitam', 'Dummy report',
            'RAHASIA_BUKTI', ?, 'RAHASIA_LOKASI', '2026-12-09T00:00:00Z',
            ?, '2026-12-09T00:00:00Z')
        """,
        (report_type, zone, status),
    )
    conn.commit()


@pytest.fixture()
def stats_db():
    """Gunakan schema utama proyek pada SQLite sementara, bukan database asli."""
    conn = sqlite3.connect(":memory:")
    schema = Path(__file__).resolve().parents[2] / "schema.sql"
    conn.executescript(schema.read_text(encoding="utf-8"))
    try:
        yield conn
    finally:
        conn.close()


def test_empty_database(stats_db):
    assert get_campus_stats(stats_db) == {
        "total_reports": 0,
        "lost_total": 0,
        "found_total": 0,
        "returned_total": 0,
        "return_rate": 0.0,
        "zones": [],
    }


@pytest.mark.parametrize(
    "returned, total, expected", [(1, 3, 33.33), (2, 2, 100.0), (0, 2, 0.0)]
)
def test_return_rate(stats_db, returned, total, expected):
    for i in range(total):
        add_report(stats_db, "found", "Fasilkom", "returned" if i < returned else "active")
    result = get_campus_stats(stats_db)
    assert result["found_total"] == total
    assert result["returned_total"] == returned
    assert result["return_rate"] == expected
    assert result["zones"] == []


def test_lost_only_no_division_by_zero(stats_db):
    add_report(stats_db, "lost", "FMIPA")
    result = get_campus_stats(stats_db)
    assert result["lost_total"] == 1
    assert result["return_rate"] == 0.0


def test_returned_only_counts_found(stats_db):
    add_report(stats_db, "lost", "FMIPA", "returned")
    add_report(stats_db, "found", "FMIPA", "resolved")
    add_report(stats_db, "found", "FMIPA", "reserved")
    add_report(stats_db, "found", "FMIPA", "returned")
    result = get_campus_stats(stats_db)
    assert result["total_reports"] == 4
    assert result["returned_total"] == 1
    assert result["return_rate"] == 33.33


def test_zone_order_ties_and_found_exclusion(stats_db):
    for zone in ("FMIPA", "Fasilkom", "Fasilkom", "Balairung"):
        add_report(stats_db, "lost", zone)
    add_report(stats_db, "lost", "Fasilkom", "resolved")
    add_report(stats_db, "found", "Stasiun UI", "returned")
    assert get_campus_stats(stats_db)["zones"] == [
        {"zone": "Fasilkom", "lost_count": 3},
        {"zone": "Balairung", "lost_count": 1},
        {"zone": "FMIPA", "lost_count": 1},
    ]


def test_statistics_read_only(stats_db):
    add_report(stats_db, "found", "Fasilkom", "returned")
    before = stats_db.total_changes
    get_campus_stats(stats_db)
    assert stats_db.total_changes == before


def test_stats_endpoint_empty(client):
    response = client.get("/stats")
    assert response.status_code == 200
    assert "Belum ada laporan kehilangan" in response.get_data(as_text=True)


def test_stats_endpoint_data_and_privacy(app, client):
    from temubalik.db import get_db

    with app.app_context():
        conn = get_db()
        add_report(conn, "lost", "Fasilkom")
        add_report(conn, "found", "FMIPA", "returned")
        add_report(conn, "found", "FMIPA")
    response = client.get("/stats")
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "50.0%" in body
    assert "Fasilkom" in body
    assert "RAHASIA_BUKTI" not in body
    assert "RAHASIA_LOKASI" not in body
    assert "stats@example.test" not in body
