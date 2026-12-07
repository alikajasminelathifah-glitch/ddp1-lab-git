"""Manajemen koneksi SQLite, inisialisasi skema, dan transaksi atomik."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from flask import Flask, current_app, g


def open_connection(db_path: str) -> sqlite3.Connection:
    """Membuka koneksi SQLite baru dengan foreign key aktif dan row_factory Row.

    Di SQLite, PRAGMA foreign_keys = ON hanya berlaku per koneksi, bukan permanen
    pada file database. Selain itu, isolation_level=None mematikan transaksi
    implisit Python sehingga kita bisa mengontrol BEGIN IMMEDIATE secara eksplisit
    pada operasi sensitif (seperti konsumsi QR dan konfirmasi ganda).
    """
    parent_dir = os.path.dirname(os.path.abspath(db_path))
    os.makedirs(parent_dir, exist_ok=True)

    conn = sqlite3.connect(db_path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def get_db() -> sqlite3.Connection:
    """Mengembalikan koneksi SQLite untuk request aktif (disimpan di flask.g)."""
    if "db" not in g:
        g.db = open_connection(current_app.config["DATABASE"])
    return g.db


def close_db(error: BaseException | None = None) -> None:
    """Menutup koneksi database di akhir request."""
    _ = error
    db: sqlite3.Connection | None = g.pop("db", None)
    if db is not None:
        db.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Context manager transaksi atomik memakai BEGIN IMMEDIATE.

    BEGIN IMMEDIATE langsung mengambil kunci tulis (write lock) sejak awal
    transaksi. Tujuannya mencegah dua request bersamaan membaca kondisi lama
    yang sama—misalnya dua pemindaian QR paralel agar token tidak terpakai ganda.
    """
    already_in_tx = conn.in_transaction
    if not already_in_tx:
        conn.execute("BEGIN IMMEDIATE;")
    try:
        yield conn
    except Exception:
        if not already_in_tx and conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise
    else:
        if not already_in_tx and conn.in_transaction:
            conn.execute("COMMIT;")


def init_db() -> None:
    """Menjalankan schema.sql untuk membuat seluruh tabel dan indeks."""
    conn = get_db()
    schema_path = Path(current_app.root_path).parent / "schema.sql"
    schema_sql = schema_path.read_text(encoding="utf-8")
    conn.executescript(schema_sql)
    # Pastikan foreign_keys tetap aktif setelah executescript selesai.
    conn.execute("PRAGMA foreign_keys = ON;")


def init_app(app: Flask) -> None:
    """Mendaftarkan cleanup koneksi dan perintah CLI init-db ke aplikasi."""
    app.teardown_appcontext(close_db)

    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Membuat tabel database dari schema.sql."""
        init_db()
        print(f"Database siap di: {app.config['DATABASE']}")
