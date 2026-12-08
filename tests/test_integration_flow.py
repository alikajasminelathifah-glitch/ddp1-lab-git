"""Pengujian integrasi end-to-end M2 + M3 (matcher) + M4 (claims) + M5 (QR handover)."""

from __future__ import annotations

import re

from flask import Flask
from flask.testing import FlaskClient

from temubalik.db import get_db


def _register_and_login(
    client: FlaskClient,
    name: str,
    email: str,
    password: str = "passwordkuat123",
) -> None:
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


def _login(client: FlaskClient, email: str, password: str = "passwordkuat123") -> None:
    client.post("/logout")
    res = client.post("/login", data={"email": email, "password": password})
    assert res.status_code == 302


def test_full_e2e_match_claim_qr_handover_and_authz(
    app: Flask, client: FlaskClient
) -> None:
    """Alur lengkap: lapor -> matching -> klaim -> verifikasi -> QR -> konfirmasi ganda."""
    # 1. Andi melapor barang hilang
    _register_and_login(client, "Andi Pemilik", "andi@ui.example")
    res = client.post(
        "/report/lost",
        data={
            "title": "Dompet kulit hitam Eiger",
            "category": "Dompet & Kartu",
            "color": "Hitam",
            "brand": "Eiger",
            "description_public": "Dompet lipat dua bahan kulit berwarna hitam.",
            "private_clue": "RAHASIA-ANDI-STIKER-BIRU",
            "location_zone": "Fasilkom",
            "location_detail_private": "RAHASIA-RUANG-2304",
            "event_at": "2026-12-08T10:00",
        },
    )
    assert res.status_code == 302

    # 2. Budi melapor barang temuan yang mirip
    client.post("/logout")
    _register_and_login(client, "Budi Penemu", "budi@ui.example")
    res = client.post(
        "/report/found",
        data={
            "title": "Dompet kulit hitam Eiger",
            "category": "Dompet & Kartu",
            "color": "Hitam",
            "brand": "Eiger",
            "description_public": "Dompet kulit hitam ditemukan di selasar.",
            "private_clue": "RAHASIA-BUDI-KARTU-PERPUS",
            "location_zone": "Fasilkom",
            "location_detail_private": "RAHASIA-DEPAN-LAB",
            "event_at": "2026-12-08T11:30",
        },
    )
    assert res.status_code == 302

    with app.app_context():
        found_id = int(
            get_db()
            .execute("SELECT id FROM items WHERE report_type = 'found' LIMIT 1")
            .fetchone()["id"]
        )

    # 3. Andi membuka /matches -> melihat kandidat temuan Budi tanpa bocor ciri rahasia
    _login(client, "andi@ui.example")
    matches_page = client.get("/matches")
    assert matches_page.status_code == 200
    matches_html = matches_page.get_data(as_text=True)
    assert "Dompet kulit hitam Eiger" in matches_html
    assert "Kategori sama: Dompet &amp; Kartu" in matches_html
    assert "RAHASIA-BUDI-KARTU-PERPUS" not in matches_html

    # 4. Andi mengajukan klaim kepemilikan
    claim_res = client.post(
        f"/claims/new/{found_id}",
        data={"evidence": "Di lipatan dalam ada kartu perpustakaan dan stiker biru kecil."},
        follow_redirects=True,
    )
    assert claim_res.status_code == 200
    claim_html = claim_res.get_data(as_text=True)
    assert "Menunggu tinjauan penemu" in claim_html
    # Pengklaim tidak boleh melihat ciri rahasia milik penemu
    assert "RAHASIA-BUDI-KARTU-PERPUS" not in claim_html

    with app.app_context():
        claim_id = int(
            get_db().execute("SELECT id FROM service_claims LIMIT 1").fetchone()["id"]
        )

    # 5. Pengguna pihak ketiga (Citra) dilarang melihat atau meninjau klaim (HTTP 403)
    client.post("/logout")
    _register_and_login(client, "Citra Asing", "citra@ui.example")
    assert client.get(f"/claims/{claim_id}").status_code == 403
    assert (
        client.post(f"/claims/{claim_id}/review", data={"decision": "approve"}).status_code
        == 403
    )

    # 6. Budi (penemu) melihat detail klaim (termasuk catatan privatnya sendiri) dan menyetujui
    _login(client, "budi@ui.example")
    review_page = client.get(f"/claims/{claim_id}").get_data(as_text=True)
    assert "RAHASIA-BUDI-KARTU-PERPUS" in review_page
    assert "kartu perpustakaan" in review_page

    approve_res = client.post(
        f"/claims/{claim_id}/review",
        data={"decision": "approve"},
        follow_redirects=False,
    )
    assert approve_res.status_code == 302
    assert f"/handoffs/{claim_id}" in approve_res.headers["Location"]

    # 7. Budi menerbitkan QR serah terima (PNG data URI + header keamanan)
    qr_res = client.post(f"/handoffs/{claim_id}/qr")
    assert qr_res.status_code == 200
    assert qr_res.headers.get("Cache-Control") == "no-store"
    assert qr_res.headers.get("Referrer-Policy") == "no-referrer"
    qr_html = qr_res.get_data(as_text=True)
    assert "data:image/png;base64," in qr_html

    token_match = re.search(r'<code class="token-code">([^<]+)</code>', qr_html)
    assert token_match is not None
    raw_token = token_match.group(1)

    # 8. Andi memverifikasi token salah -> ditolak, lalu token benar -> WAITING_FINDER
    _login(client, "andi@ui.example")
    bad_scan = client.post(
        f"/handoffs/{claim_id}/confirm-claimant",
        data={"token": "token-ngawur-123"},
        follow_redirects=True,
    )
    assert "Token tidak valid" in bad_scan.get_data(as_text=True)

    good_scan = client.post(
        f"/handoffs/{claim_id}/confirm-claimant",
        data={"token": raw_token},
        follow_redirects=True,
    )
    assert "Kode QR valid!" in good_scan.get_data(as_text=True)

    # Token tidak bisa dipakai ulang
    replay_scan = client.post(
        f"/handoffs/{claim_id}/confirm-claimant",
        data={"token": raw_token},
        follow_redirects=True,
    )
    assert "Token sudah digunakan" in replay_scan.get_data(as_text=True)

    # 9. Budi melakukan konfirmasi akhir -> klaim COMPLETED dan item atomik menjadi returned
    _login(client, "budi@ui.example")
    finish_res = client.post(
        f"/handoffs/{claim_id}/confirm-finder",
        follow_redirects=True,
    )
    assert finish_res.status_code == 200
    assert "Serah terima selesai" in finish_res.get_data(as_text=True)

    with app.app_context():
        conn = get_db()
        claim_status = conn.execute(
            "SELECT status FROM service_claims WHERE id = ?", (claim_id,)
        ).fetchone()["status"]
        item_status = conn.execute(
            "SELECT status FROM items WHERE id = ?", (found_id,)
        ).fetchone()["status"]
        notif_count = conn.execute("SELECT COUNT(*) AS c FROM notifications").fetchone()["c"]
        assert claim_status == "COMPLETED"
        assert item_status == "returned"
        assert int(notif_count) >= 3
