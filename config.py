"""Konfigurasi aplikasi TemuBalik UI dari environment variable."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


class Config:
    """Konfigurasi standar untuk pengembangan lokal dan produksi."""

    FLASK_ENV: str = os.environ.get("FLASK_ENV", "development").lower()
    IS_PRODUCTION: bool = FLASK_ENV == "production"

    # Di produksi, SECRET_KEY wajib berasal dari environment variable agar tidak
    # ada rahasia yang tersimpan di kode sumber.
    SECRET_KEY: str = os.environ.get(
        "SECRET_KEY",
        "" if IS_PRODUCTION else "dev-only-temubalik-ui-ganti-di-produksi",
    )

    # Path absolut memastikan SQLite tetap mengarah ke file yang sama
    # baik saat dijalankan dari terminal lokal maupun WSGI di PythonAnywhere.
    INSTANCE_DIR: Path = BASE_DIR / "instance"
    DATABASE: str = str(INSTANCE_DIR / "temubalik.db")

    # BASE_URL dipakai untuk membentuk URL di dalam QR dan tautan embed Discord
    # agar mengarah ke alamat publik HTTPS saat deploy, bukan localhost.
    BASE_URL: str = os.environ.get("BASE_URL", "http://127.0.0.1:5000").rstrip("/")

    # Integrasi opsional Discord Webhook (kosong = nonaktif, fail-safe timeout singkat)
    DISCORD_WEBHOOK_URL: str = os.environ.get("DISCORD_WEBHOOK_URL", "").strip()
    DISCORD_WEBHOOK_TIMEOUT: float = 3.0

    # Keamanan sesi & CSRF
    WTF_CSRF_ENABLED: bool = True
    WTF_CSRF_TIME_LIMIT: int | None = 3600
    SESSION_COOKIE_HTTPONLY: bool = True
    SESSION_COOKIE_SAMESITE: str = "Lax"
    SESSION_COOKIE_SECURE: bool = IS_PRODUCTION
    REMEMBER_COOKIE_HTTPONLY: bool = True
    REMEMBER_COOKIE_SECURE: bool = IS_PRODUCTION
    MAX_CONTENT_LENGTH: int = 1 * 1024 * 1024  # 1 MB batas payload form
