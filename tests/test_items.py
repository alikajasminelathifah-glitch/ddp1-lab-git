"""Pengujian M2: lapor hilang/temuan (TC03-TC04), privasi (TC20), filter, dan pagination."""

from __future__ import annotations

from flask import Flask
from flask.testing import FlaskClient

from temubalik.db import get_db


def _register_and_login(
    client: FlaskClient,
    name: str,
    email: str,
    password: str = "passwordkuat123",
) -> None:
    """Helper mendaftarkan akun baru lalu masuk ke sesi test client."""
    client.post(
        "/register",
        data={
            "name": name,
            "email": email,
            "password": password,
            "password_confirm": password,
        },
    )
    res = client.post("/login", data={"email": email, "password": password})
    assert res.status_code == 302


def test_tc03_report_lost_item_saved_with_utc_time(app: Flask, client: FlaskClient) -> None:
    """TC03: Laporan barang hilang tersimpan dengan waktu UTC dan status log awal."""
    _register_and_login(client, "Andi Pratama", "andi@ui.example")

    response = client.post(
        "/report/lost",
        data={
            "title": "Dompet kulit hitam",
            "category": "Dompet & Kartu",
            "color": "Hitam",
            "brand": "Eiger",
            "description_public": "Dompet lipat dua bahan kulit sintetis.",
            "private_clue": "Ada stiker biru kecil di lipatan dalam.",
            "location_zone": "Fasilkom",
            "location_detail_private": "Dekat ruang 2304 lantai 2.",
            "event_at": "2026-12-07T14:30",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert "Dompet kulit hitam" in body
    assert "Ada stiker biru kecil di lipatan dalam." in body

    with app.app_context():
        conn = get_db()
        row = conn.execute("SELECT * FROM items WHERE title = ?", ("Dompet kulit hitam",)).fetchone()
        assert row is not None
        assert row["report_type"] == "lost"
        assert row["status"] == "active"
        # 14:30 WIB harus tersimpan sebagai 07:30:00 UTC
        assert row["event_at"] == "2026-12-07 07:30:00"

        log = conn.execute(
            "SELECT * FROM status_logs WHERE entity_type = 'item' AND entity_id = ?",
            (row["id"],),
        ).fetchone()
        assert log is not None
        assert log["new_status"] == "active"


def test_tc04_report_found_item_saved(app: Flask, client: FlaskClient) -> None:
    """TC04: Laporan barang temuan tersimpan dengan merek opsional kosong."""
    _register_and_login(client, "Budi Santoso", "budi@ui.example")

    response = client.post(
        "/report/found",
        data={
            "title": "Botol minum biru",
            "category": "Botol & Wadah",
            "color": "Biru",
            "brand": "",
            "description_public": "Botol stainless tutup ulir hitam.",
            "private_clue": "Ada inisial BS tergores di bagian bawah.",
            "location_zone": "Perpustakaan UI",
            "location_detail_private": "Meja baca lantai 2 dekat jendela.",
            "event_at": "2026-12-07T16:00",
        },
        follow_redirects=False,
    )
    assert response.status_code == 302

    with app.app_context():
        row = get_db().execute(
            "SELECT report_type, brand, event_at FROM items WHERE title = ?",
            ("Botol minum biru",),
        ).fetchone()
        assert row is not None
        assert row["report_type"] == "found"
        assert row["brand"] is None
        assert row["event_at"] == "2026-12-07 09:00:00"


def test_tc20_private_clue_and_location_hidden_from_other_users(
    app: Flask, client: FlaskClient
) -> None:
    """TC20: Pengguna lain maupun tamu tidak pernah melihat ciri rahasia dan detail lokasi privat."""
    _register_and_login(client, "Andi Pratama", "andi@ui.example")
    client.post(
        "/report/lost",
        data={
            "title": "Dompet kulit hitam",
            "category": "Dompet & Kartu",
            "color": "Hitam",
            "brand": "Eiger",
            "description_public": "Dompet lipat dua berwarna hitam.",
            "private_clue": "RAHASIA-STIKER-NAGA-99",
            "location_zone": "Fasilkom",
            "location_detail_private": "RAHASIA-KURSI-BELAKANG-2304",
            "event_at": "2026-12-07T10:00",
        },
    )

    with app.app_context():
        item_id = int(
            get_db().execute("SELECT id FROM items LIMIT 1").fetchone()["id"]
        )

    # 1. Pelapor asli BISA melihat informasi privat
    owner_page = client.get(f"/items/{item_id}").get_data(as_text=True)
    assert "RAHASIA-STIKER-NAGA-99" in owner_page
    assert "RAHASIA-KURSI-BELAKANG-2304" in owner_page

    # 2. Tamu tanpa login TIDAK boleh melihat informasi privat
    client.post("/logout")
    guest_page = client.get(f"/items/{item_id}").get_data(as_text=True)
    assert "Dompet kulit hitam" in guest_page
    assert "RAHASIA-STIKER-NAGA-99" not in guest_page
    assert "RAHASIA-KURSI-BELAKANG-2304" not in guest_page

    # 3. Pengguna login lain (Budi) TIDAK boleh melihat informasi privat
    _register_and_login(client, "Budi Santoso", "budi@ui.example")
    other_page = client.get(f"/items/{item_id}").get_data(as_text=True)
    assert "Dompet kulit hitam" in other_page
    assert "RAHASIA-STIKER-NAGA-99" not in other_page
    assert "RAHASIA-KURSI-BELAKANG-2304" not in other_page


def test_validation_preserves_input_on_error(client: FlaskClient) -> None:
    """Input pengguna tetap dipertahankan saat validasi formulir gagal."""
    _register_and_login(client, "Citra Dewi", "citra@ui.example")

    response = client.post(
        "/report/lost",
        data={
            "title": "Kacamata frame bulat",
            "category": "Kategori-Tidak-Valid",
            "color": "Hitam",
            "brand": "RayBan",
            "description_public": "Kacamata baca lensa bening.",
            "private_clue": "Engsel kiri agak longgar.",
            "location_zone": "Fasilkom",
            "location_detail_private": "",
            "event_at": "bukan-tanggal",
        },
    )
    body = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Pilih salah satu kategori barang" in body
    assert "Format waktu tidak dikenali" in body
    assert 'value="Kacamata frame bulat"' in body
    assert 'value="RayBan"' in body


def test_search_filter_pagination_and_xss_autoescape(client: FlaskClient) -> None:
    """Pencarian, filter kategori/area, pagination 12 item, dan autoescape HTML berjalan benar."""
    _register_and_login(client, "Andi Pratama", "andi@ui.example")

    # Buat 14 laporan untuk memicu pagination halaman 1 (12 item) dan halaman 2 (2 item)
    for idx in range(1, 15):
        client.post(
            "/report/found" if idx % 2 == 0 else "/report/lost",
            data={
                "title": f"Barang Uji {idx:02d}" if idx != 1 else "<script>alert(1)</script> Kunci",
                "category": "Kunci" if idx <= 3 else "Lainnya",
                "color": "Hitam",
                "brand": "",
                "description_public": f"Deskripsi publik item ke-{idx}.",
                "private_clue": "",
                "location_zone": "Balairung" if idx == 2 else "Fasilkom",
                "location_detail_private": "",
                "event_at": "2026-12-07T11:00",
            },
        )

    page1 = client.get("/items?page=1").get_data(as_text=True)
    assert "Halaman 1 dari 2" in page1

    page2 = client.get("/items?page=2").get_data(as_text=True)
    assert "Halaman 2 dari 2" in page2
    # Pastikan script XSS ter-escape menjadi entitas HTML, bukan dieksekusi mentah
    assert "<script>alert(1)</script>" not in page2
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in page2

    filtered = client.get("/items?category=Kunci&location_zone=Balairung").get_data(
        as_text=True
    )
    assert "Barang Uji 02" in filtered
    assert "Barang Uji 03" not in filtered
