"""Pengujian M1: registrasi (TC01-TC02), login, CSRF (TC19), FK (TC21), dan waktu (TC22)."""

from __future__ import annotations

import sqlite3

import pytest
from flask import Flask
from flask.testing import FlaskClient

from temubalik.auth import is_safe_redirect_url
from temubalik.db import get_db, open_connection
from temubalik.timeutils import parse_utc, utc_str_to_wib_display, wib_input_to_utc_str


def test_tc01_register_new_email_succeeds(app: Flask, client: FlaskClient) -> None:
    """TC01: Registrasi dengan email baru menyimpan akun dengan password ter-hash."""
    response = client.post(
        "/register",
        data={
            "name": "Andi Pratama",
            "email": "andi@ui.example",
            "password": "passwordkuat123",
            "password_confirm": "passwordkuat123",
        },
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert "Akun berhasil dibuat" in response.get_data(as_text=True)

    with app.app_context():
        row = get_db().execute(
            "SELECT name, email, password_hash, role FROM users WHERE email = ?",
            ("andi@ui.example",),
        ).fetchone()
        assert row is not None
        assert row["name"] == "Andi Pratama"
        assert row["role"] == "student"
        assert row["password_hash"] != "passwordkuat123"


def test_tc02_register_duplicate_email_rejected(client: FlaskClient) -> None:
    """TC02: Registrasi email duplikat ditolak dengan pesan jelas dan input dipertahankan."""
    payload = {
        "name": "Budi Santoso",
        "email": "budi@ui.example",
        "password": "passwordkuat123",
        "password_confirm": "passwordkuat123",
    }
    first = client.post("/register", data=payload)
    assert first.status_code == 302

    second = client.post("/register", data=payload)
    body = second.get_data(as_text=True)
    assert second.status_code == 200
    assert "Email ini sudah terdaftar" in body
    assert 'value="Budi Santoso"' in body


def test_login_logout_and_open_redirect_blocked(client: FlaskClient) -> None:
    """Login berhasil, logout via POST berjalan, dan open redirect eksternal ditolak."""
    assert is_safe_redirect_url("/dashboard") is True
    assert is_safe_redirect_url("https://jahat.example/phish") is False
    assert is_safe_redirect_url("//jahat.example/phish") is False
    assert is_safe_redirect_url("/\\jahat.example") is False

    client.post(
        "/register",
        data={
            "name": "Citra Dewi",
            "email": "citra@ui.example",
            "password": "passwordkuat123",
            "password_confirm": "passwordkuat123",
        },
    )

    response = client.post(
        "/login?next=https://jahat.example",
        data={"email": "citra@ui.example", "password": "passwordkuat123"},
        follow_redirects=False,
    )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")

    logout_res = client.post("/logout", follow_redirects=True)
    assert logout_res.status_code == 200
    assert "sudah keluar" in logout_res.get_data(as_text=True)


def test_tc19_post_without_csrf_token_is_rejected(csrf_client: FlaskClient) -> None:
    """TC19: Request POST tanpa token CSRF ditolak dengan HTTP 400."""
    response = csrf_client.post(
        "/register",
        data={
            "name": "Tanpa CSRF",
            "email": "nocsrf@ui.example",
            "password": "passwordkuat123",
            "password_confirm": "passwordkuat123",
        },
    )
    assert response.status_code == 400


def test_tc21_foreign_keys_enforced_on_new_connection(app: Flask) -> None:
    """TC21: Koneksi SQLite baru menolak laporan dengan reporter_id yang tidak ada."""
    fresh_conn = open_connection(app.config["DATABASE"])
    try:
        with pytest.raises(sqlite3.IntegrityError):
            fresh_conn.execute(
                """
                INSERT INTO items (
                    reporter_id, report_type, title, category, color,
                    description_public, location_zone, event_at, created_at
                )
                VALUES (99999, 'lost', 'Dompet', 'Dompet & Kartu', 'Hitam',
                        'Dompet kulit', 'Fasilkom', '2026-12-07 07:00:00',
                        '2026-12-07 07:05:00')
                """
            )
    finally:
        fresh_conn.close()


def test_tc22_wib_datetime_local_converted_to_utc_and_displayed_back() -> None:
    """TC22: Input datetime-local (WIB) tersimpan sebagai UTC dan tampil kembali sebagai WIB."""
    utc_str = wib_input_to_utc_str("2026-12-07T14:30")
    assert utc_str == "2026-12-07 07:30:00"

    dt = parse_utc(utc_str)
    assert dt.hour == 7
    assert dt.minute == 30
    assert utc_str_to_wib_display(utc_str) == "7 Des 2026, 14:30 WIB"
