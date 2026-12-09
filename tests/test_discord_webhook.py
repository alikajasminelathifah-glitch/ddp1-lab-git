"""Pengujian integrasi Discord Webhook (validasi URL, privasi payload, & fail-safe)."""

from __future__ import annotations

import json
import urllib.error
from unittest.mock import MagicMock, patch

from flask import Flask
from flask.testing import FlaskClient

from temubalik.services.discord_webhook import (
    COLOR_FOUND_COBALT,
    COLOR_LOST_GOLD,
    COLOR_RETURNED_GREEN,
    build_handover_completed_payload,
    build_item_report_payload,
    is_valid_discord_webhook_url,
    send_discord_payload,
)


def test_webhook_url_validation() -> None:
    """Hanya URL resmi Discord Webhook berbasis HTTPS yang diterima."""
    assert is_valid_discord_webhook_url("https://discord.com/api/webhooks/123/abc") is True
    assert is_valid_discord_webhook_url("https://discordapp.com/api/webhooks/123/abc") is True
    assert is_valid_discord_webhook_url("") is False
    assert is_valid_discord_webhook_url(None) is False
    assert is_valid_discord_webhook_url("http://discord.com/api/webhooks/123/abc") is False
    assert is_valid_discord_webhook_url("https://evil.example/api/webhooks/123/abc") is False


def test_build_payloads_have_expected_colors_and_public_fields() -> None:
    """Payload embed Discord menyusun warna & field publik dengan benar."""
    lost_payload = build_item_report_payload(
        item_id=7,
        report_type="lost",
        title="Dompet kulit hitam Eiger",
        category="Dompet & Kartu",
        color="Hitam",
        brand="Eiger",
        location_zone="Fasilkom",
        description_public="Dompet lipat dua warna hitam.",
        event_at_wib="09 Des 2026, 14:30 WIB",
        match_count=2,
        base_url="https://auradmrch.pythonanywhere.com",
    )
    embed = lost_payload["embeds"][0]
    assert embed["color"] == COLOR_LOST_GOLD
    assert embed["url"] == "https://auradmrch.pythonanywhere.com/items/7"
    assert "2 kandidat mirip" in embed["description"]

    found_payload = build_item_report_payload(
        item_id=8,
        report_type="found",
        title="Kunci motor Honda",
        category="Kunci",
        color="Perak/Emas",
        brand=None,
        location_zone="Perpustakaan UI",
        description_public="Ditemukan di area parkir sepeda.",
        event_at_wib="09 Des 2026, 15:00 WIB",
    )
    assert found_payload["embeds"][0]["color"] == COLOR_FOUND_COBALT

    done_payload = build_handover_completed_payload(
        item_id=8,
        title="Kunci motor Honda",
        category="Kunci",
        location_zone="Perpustakaan UI",
        base_url="https://auradmrch.pythonanywhere.com",
    )
    assert done_payload["embeds"][0]["color"] == COLOR_RETURNED_GREEN
    assert "Sudah dikembalikan" in str(done_payload)


def test_send_discord_payload_handles_success_and_network_failure() -> None:
    """Pengiriman sukses mengembalikan True dan kegagalan jaringan tertangkap aman."""
    sample = {"username": "TemuBalik UI", "embeds": []}
    url = "https://discord.com/api/webhooks/999/test-token"

    fake_resp = MagicMock()
    fake_resp.status = 204
    fake_cm = MagicMock()
    fake_cm.__enter__.return_value = fake_resp

    with patch("urllib.request.urlopen", return_value=fake_cm) as mocked:
        assert send_discord_payload(url, sample, timeout=2.0) is True
        mocked.assert_called_once()

    with patch(
        "urllib.request.urlopen",
        side_effect=urllib.error.URLError("koneksi diblokir"),
    ):
        assert send_discord_payload(url, sample, timeout=2.0) is False


def test_report_lost_sends_public_only_discord_embed_and_is_failsafe(
    app: Flask, client: FlaskClient
) -> None:
    """POST /report/lost mengirim embed publik tanpa ciri rahasia & tetap sukses bila gagal."""
    app.config["DISCORD_WEBHOOK_URL"] = "https://discord.com/api/webhooks/111/demo-token"
    app.config["DISCORD_WEBHOOK_ALLOW_IN_TESTING"] = True

    client.post(
        "/register",
        data={
            "name": "Andi Demo",
            "email": "andi.discord@ui.example",
            "password": "passwordkuat123",
            "password_confirm": "passwordkuat123",
        },
    )
    client.post(
        "/login",
        data={"email": "andi.discord@ui.example", "password": "passwordkuat123"},
    )

    captured_payloads: list[dict[str, object]] = []

    def _fake_urlopen(req: object, timeout: float = 3.0) -> MagicMock:
        _ = timeout
        raw = getattr(req, "data", b"{}")
        captured_payloads.append(json.loads(raw.decode("utf-8")))
        resp = MagicMock()
        resp.status = 204
        cm = MagicMock()
        cm.__enter__.return_value = resp
        return cm

    with patch("urllib.request.urlopen", side_effect=_fake_urlopen):
        res = client.post(
            "/report/lost",
            data={
                "title": "Dompet Eiger Hitam",
                "category": "Dompet & Kartu",
                "color": "Hitam",
                "brand": "Eiger",
                "description_public": "Dompet lipat dua berwarna hitam.",
                "private_clue": "RAHASIA-STIKER-BIRU-JANGAN-BOCOR",
                "location_zone": "Fasilkom",
                "location_detail_private": "RAHASIA-RUANG-2304",
                "event_at": "2026-12-09T10:00",
            },
        )
        assert res.status_code == 302

    assert len(captured_payloads) == 1
    serialized = json.dumps(captured_payloads[0])
    assert "Dompet Eiger Hitam" in serialized
    assert "Fasilkom" in serialized
    assert "RAHASIA-STIKER-BIRU-JANGAN-BOCOR" not in serialized
    assert "RAHASIA-RUANG-2304" not in serialized

    # Meskipun jaringan ke Discord error, penyimpanan laporan tetap sukses (302)
    with patch(
        "urllib.request.urlopen",
        side_effect=urllib.error.URLError("outbound blocked"),
    ):
        res2 = client.post(
            "/report/found",
            data={
                "title": "Tumbler Biru",
                "category": "Botol & Wadah",
                "color": "Biru",
                "brand": "LocknLock",
                "description_public": "Tumbler biru dekat ruang baca.",
                "private_clue": "RAHASIA-GORESAN-BAWAH",
                "location_zone": "Perpustakaan UI",
                "location_detail_private": "RAHASIA-MEJA-4",
                "event_at": "2026-12-09T11:00",
            },
        )
        assert res2.status_code == 302
