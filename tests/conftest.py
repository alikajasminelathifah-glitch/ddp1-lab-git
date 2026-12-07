"""Fixture pytest bersama untuk database SQLite sementara dan test client."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from flask import Flask
from flask.testing import FlaskClient

from temubalik import create_app
from temubalik.db import init_db


@pytest.fixture()
def app(tmp_path: Path) -> Iterator[Flask]:
    """Aplikasi Flask dengan database terisolasi sementara (CSRF nonaktif untuk tes unit)."""
    db_file = tmp_path / "test_temubalik.db"
    flask_app = create_app(
        {
            "TESTING": True,
            "DATABASE": str(db_file),
            "SECRET_KEY": "test-secret-key",
            "BASE_URL": "https://demo.temubalik.example",
            "WTF_CSRF_ENABLED": False,
        }
    )
    with flask_app.app_context():
        init_db()
    yield flask_app


@pytest.fixture()
def client(app: Flask) -> FlaskClient:
    """Client HTTP Flask untuk pengujian endpoint."""
    return app.test_client()


@pytest.fixture()
def csrf_client(tmp_path: Path) -> Iterator[FlaskClient]:
    """Client HTTP dengan CSRFProtect aktif penuh untuk menguji TC19."""
    db_file = tmp_path / "test_csrf.db"
    flask_app = create_app(
        {
            "TESTING": True,
            "DATABASE": str(db_file),
            "SECRET_KEY": "test-csrf-secret",
            "BASE_URL": "https://demo.temubalik.example",
            "WTF_CSRF_ENABLED": True,
        }
    )
    with flask_app.app_context():
        init_db()
    yield flask_app.test_client()
