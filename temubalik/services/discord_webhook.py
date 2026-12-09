"""Integrasi notifikasi satu arah ke Discord Webhook (hanya data publik, fail-safe)."""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Any

from flask import current_app

logger = logging.getLogger(__name__)

ALLOWED_WEBHOOK_PREFIXES: tuple[str, ...] = (
    "https://discord.com/api/webhooks/",
    "https://discordapp.com/api/webhooks/",
    "https://ptb.discord.com/api/webhooks/",
    "https://canary.discord.com/api/webhooks/",
)

COLOR_LOST_GOLD = 0xFACC15
COLOR_FOUND_COBALT = 0x3B82F6
COLOR_RETURNED_GREEN = 0x22C55E


def is_valid_discord_webhook_url(url: str | None) -> bool:
    """Memastikan URL benar-benar endpoint resmi Discord Webhook lewat HTTPS."""
    if not url:
        return False
    cleaned = url.strip()
    return any(cleaned.startswith(prefix) for prefix in ALLOWED_WEBHOOK_PREFIXES)


def _truncate(text: str, limit: int) -> str:
    """Memotong teks panjang dengan rapi agar aman untuk batas embed Discord."""
    cleaned = " ".join(text.split())
    if len(cleaned) <= limit:
        return cleaned
    return cleaned[: max(1, limit - 1)].rstrip() + "…"


def _build_public_item_url(base_url: str | None, item_id: int) -> str | None:
    """Menyusun tautan halaman detail barang bila BASE_URL valid."""
    if not base_url:
        return None
    cleaned = base_url.strip().rstrip("/")
    if not cleaned.startswith(("http://", "https://")):
        return None
    return f"{cleaned}/items/{int(item_id)}"


def build_item_report_payload(
    *,
    item_id: int,
    report_type: str,
    title: str,
    category: str,
    color: str,
    brand: str | None,
    location_zone: str,
    description_public: str,
    event_at_wib: str,
    match_count: int = 0,
    base_url: str | None = None,
) -> dict[str, Any]:
    """Membentuk payload Discord Embed khusus informasi publik laporan baru.

    Ciri rahasia (private_clue) dan detail lokasi privat sengaja tidak diterima
    oleh fungsi ini agar proteksi Blind Verification tetap terjaga.
    """
    is_lost = report_type == "lost"
    prefix = "🔎 Laporan Barang Hilang" if is_lost else "✅ Laporan Barang Temuan"
    embed_color = COLOR_LOST_GOLD if is_lost else COLOR_FOUND_COBALT

    summary_lines = [_truncate(description_public, 220)]
    if match_count > 0:
        summary_lines.append(
            f"✨ **Smart Matching menemukan {match_count} kandidat mirip!**"
        )
    summary_lines.append(
        "🔒 *Ciri rahasia barang disimpan privat untuk Blind Verification.*"
    )

    embed: dict[str, Any] = {
        "title": f"{prefix}: {_truncate(title, 120)}",
        "description": "\n\n".join(summary_lines),
        "color": embed_color,
        "fields": [
            {"name": "Kategori", "value": category, "inline": True},
            {"name": "Warna", "value": color, "inline": True},
            {"name": "Area Kampus", "value": location_zone, "inline": True},
            {"name": "Merek", "value": brand or "-", "inline": True},
            {"name": "Waktu Kejadian", "value": event_at_wib, "inline": True},
        ],
        "footer": {
            "text": "TemuBalik UI · Kampus UI Depok (Data Publik Saja)",
        },
    }

    item_url = _build_public_item_url(base_url, item_id)
    if item_url:
        embed["url"] = item_url

    return {
        "username": "TemuBalik UI",
        "embeds": [embed],
    }


def build_handover_completed_payload(
    *,
    item_id: int,
    title: str,
    category: str,
    location_zone: str,
    base_url: str | None = None,
) -> dict[str, Any]:
    """Membentuk payload Discord Embed saat serah terima QR selesai dikonfirmasi ganda."""
    embed: dict[str, Any] = {
        "title": f"🎉 Barang Berhasil Dikembalikan: {_truncate(title, 120)}",
        "description": (
            f"Serah terima barang di area **{location_zone}** telah selesai "
            "dikonfirmasi oleh pemilik dan penemu melalui QR 3 menit."
        ),
        "color": COLOR_RETURNED_GREEN,
        "fields": [
            {"name": "Kategori", "value": category, "inline": True},
            {"name": "Area Kampus", "value": location_zone, "inline": True},
            {"name": "Status", "value": "Sudah dikembalikan ✓", "inline": True},
        ],
        "footer": {
            "text": "TemuBalik UI · Konfirmasi Ganda Atomik",
        },
    }

    item_url = _build_public_item_url(base_url, item_id)
    if item_url:
        embed["url"] = item_url

    return {
        "username": "TemuBalik UI",
        "embeds": [embed],
    }


def send_discord_payload(
    webhook_url: str | None,
    payload: dict[str, Any],
    *,
    timeout: float = 3.0,
) -> bool:
    """Mengirim JSON payload ke Discord Webhook secara fail-safe tanpa library luar."""
    if not is_valid_discord_webhook_url(webhook_url):
        return False

    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url=str(webhook_url).strip(),
        data=body,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "TemuBalikUI/1.0 (Campus Lost and Found Prototype)",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status = getattr(resp, "status", 200)
            return 200 <= int(status) < 300
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        logger.warning("Gagal mengirim notifikasi Discord Webhook: %s", exc)
        return False


def _resolve_active_webhook_config() -> tuple[str | None, float, str | None]:
    """Mengambil konfigurasi webhook aktif dari Flask app (nonaktif saat pytest)."""
    if current_app.config.get("TESTING") and not current_app.config.get(
        "DISCORD_WEBHOOK_ALLOW_IN_TESTING"
    ):
        return None, 3.0, None

    webhook_url = str(current_app.config.get("DISCORD_WEBHOOK_URL", "") or "").strip()
    if not is_valid_discord_webhook_url(webhook_url):
        return None, 3.0, None

    timeout = float(current_app.config.get("DISCORD_WEBHOOK_TIMEOUT", 3.0))
    base_url = str(current_app.config.get("BASE_URL", "") or "").strip() or None
    return webhook_url, timeout, base_url


def notify_discord_new_item(
    *,
    item_id: int,
    report_type: str,
    title: str,
    category: str,
    color: str,
    brand: str | None,
    location_zone: str,
    description_public: str,
    event_at_wib: str,
    match_count: int = 0,
) -> bool:
    """Menyiarkan laporan barang publik baru ke Discord jika webhook aktif."""
    webhook_url, timeout, base_url = _resolve_active_webhook_config()
    if not webhook_url:
        return False

    payload = build_item_report_payload(
        item_id=item_id,
        report_type=report_type,
        title=title,
        category=category,
        color=color,
        brand=brand,
        location_zone=location_zone,
        description_public=description_public,
        event_at_wib=event_at_wib,
        match_count=match_count,
        base_url=base_url,
    )
    return send_discord_payload(webhook_url, payload, timeout=timeout)


def notify_discord_handover_completed(
    *,
    item_id: int,
    title: str,
    category: str,
    location_zone: str,
) -> bool:
    """Menyiarkan kabar pengembalian barang yang telah selesai ke Discord."""
    webhook_url, timeout, base_url = _resolve_active_webhook_config()
    if not webhook_url:
        return False

    payload = build_handover_completed_payload(
        item_id=item_id,
        title=title,
        category=category,
        location_zone=location_zone,
        base_url=base_url,
    )
    return send_discord_payload(webhook_url, payload, timeout=timeout)
