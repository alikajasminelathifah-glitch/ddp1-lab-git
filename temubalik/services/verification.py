"""Service pengajuan dan verifikasi klaim kepemilikan.

Route Flask bertanggung jawab atas autentikasi, ID aktor dari sesi,
keberadaan laporan temuan, serta identitas penemunya. Service menerima
koneksi SQLite dan mengelola transaksi bisnis tanpa bergantung pada HTTP.
Status klaim: PENDING -> APPROVED atau REJECTED. Handover mengubah klaim
APPROVED menjadi COMPLETED setelah kedua pihak mengonfirmasi.
"""

import sqlite3
import time
from contextlib import contextmanager


class ServiceError(ValueError):
    """Operasi bisnis tidak valid; route dapat mengubahnya menjadi respons 4xx."""


@contextmanager
def transaksi(conn):
    """Kelola transaksi SQLite mandiri dengan commit atau rollback.

    BEGIN IMMEDIATE memperoleh write lock sebelum pembacaan status agar
    validasi dan perubahan data tidak disela oleh writer lain. Pemanggil
    harus memberikan koneksi tanpa transaksi aktif.
    """
    if conn.in_transaction:
        raise ServiceError("Service memerlukan koneksi tanpa transaksi aktif")
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def init_schema(conn):
    """Siapkan tabel klaim, handover, dan indeks unik secara idempoten.

    Tabel service bersifat terpisah dari tabel laporan utama. Indeks parsial
    mencegah klaim aktif ganda dan lebih dari satu klaim pemenang per laporan.
    Validitas referensi laporan/pengguna harus diperiksa oleh backend karena
    tabel ini belum memiliki foreign key ke tabel laporan/pengguna utama.
    """
    if conn.in_transaction:
        raise ServiceError("Setup memerlukan koneksi tanpa transaksi aktif")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS service_claims (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        found_report_id INTEGER NOT NULL,
        claimant_id INTEGER NOT NULL,
        finder_id INTEGER NOT NULL,
        evidence TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'PENDING'
            CHECK(status IN ('PENDING','APPROVED','REJECTED','COMPLETED')),
        created_at INTEGER NOT NULL,
        CHECK(claimant_id <> finder_id)
    );
    CREATE UNIQUE INDEX IF NOT EXISTS service_one_active_claim
    ON service_claims(found_report_id, claimant_id)
    WHERE status IN ('PENDING','APPROVED','COMPLETED');
    CREATE UNIQUE INDEX IF NOT EXISTS service_one_winner
    ON service_claims(found_report_id)
    WHERE status IN ('APPROVED','COMPLETED');
    CREATE TABLE IF NOT EXISTS service_handovers (
        claim_id INTEGER PRIMARY KEY REFERENCES service_claims(id),
        token_hash TEXT NOT NULL,
        expires_at INTEGER NOT NULL,
        claimant_confirmed_at INTEGER,
        finder_confirmed_at INTEGER
    );
    """)


def _klaim(conn, claim_id):
    """Ambil klaim sebagai dictionary atau raise ServiceError jika tidak ada."""
    cursor = conn.execute("SELECT * FROM service_claims WHERE id = ?", (claim_id,))
    row = cursor.fetchone()
    if row is None:
        raise ServiceError("Klaim tidak ditemukan")
    return dict(zip([d[0] for d in cursor.description], row))


def _id_valid(value):
    """Terima integer positif; bool tidak dianggap sebagai ID."""
    return type(value) is int and value > 0


def buat_klaim(conn, found_report_id, claimant_id, finder_id, bukti):
    """Buat klaim PENDING dan kembalikan ID klaim baru.

    Bukti wajib berupa teks 10–2000 karakter setelah spasi tepi dibuang.
    Route wajib memvalidasi found_report_id dan finder_id dari tabel laporan,
    serta mengambil claimant_id dari sesi, bukan dari input bebas pengguna.
    Raise ServiceError jika validasi atau aturan bisnis tidak terpenuhi.
    """
    if not all(_id_valid(x) for x in (found_report_id, claimant_id, finder_id)):
        raise ServiceError("ID tidak valid")
    if claimant_id == finder_id:
        raise ServiceError("Tidak dapat mengklaim laporan sendiri")
    if not isinstance(bukti, str) or not 10 <= len(bukti.strip()) <= 2000:
        raise ServiceError("Bukti harus terdiri dari 10–2000 karakter")
    with transaksi(conn):
        sudah_ada = conn.execute(
            "SELECT 1 FROM service_claims WHERE found_report_id = ? "
            "AND status IN ('APPROVED','COMPLETED')", (found_report_id,)
        ).fetchone()
        if sudah_ada:
            raise ServiceError("Barang sudah memiliki klaim yang disetujui")
        try:
            cur = conn.execute("""INSERT INTO service_claims
                (found_report_id, claimant_id, finder_id, evidence, created_at)
                VALUES (?, ?, ?, ?, ?)""",
                (found_report_id, claimant_id, finder_id, bukti.strip(), int(time.time())))
        except sqlite3.IntegrityError as exc:
            raise ServiceError("Klaim aktif untuk barang ini sudah ada") from exc
        return cur.lastrowid


def lihat_klaim(conn, claim_id, actor_id):
    """Kembalikan klaim beserta bukti hanya untuk penemu atau pengklaim."""
    klaim = _klaim(conn, claim_id)
    if actor_id not in (klaim["finder_id"], klaim["claimant_id"]):
        raise ServiceError("Tidak berhak melihat klaim")
    return klaim


def verifikasi_klaim(conn, claim_id, finder_id, setujui):
    """Terima keputusan boolean dari penemu untuk klaim PENDING.

    Persetujuan menolak seluruh klaim PENDING lain pada laporan yang sama
    dalam satu transaksi. Penolakan hanya mengubah klaim yang sedang dinilai.
    Hasil matching tidak pernah digunakan sebagai persetujuan otomatis.
    Kembalikan status baru atau raise ServiceError jika transisi tidak sah.
    """
    if type(setujui) is not bool:
        raise ServiceError("Keputusan harus boolean")
    with transaksi(conn):
        klaim = _klaim(conn, claim_id)
        if klaim["finder_id"] != finder_id:
            raise ServiceError("Hanya penemu yang dapat memverifikasi")
        if klaim["status"] != "PENDING":
            raise ServiceError("Klaim tidak dalam status PENDING")
        status = "APPROVED" if setujui else "REJECTED"
        try:
            conn.execute("UPDATE service_claims SET status = ? WHERE id = ?", (status, claim_id))
        except sqlite3.IntegrityError as exc:
            raise ServiceError("Barang sudah memiliki klaim yang disetujui") from exc
        # Cegah beberapa penerima untuk satu barang dalam transaksi yang sama.
        if setujui:
            conn.execute("""UPDATE service_claims SET status = 'REJECTED'
                WHERE found_report_id = ? AND id <> ? AND status = 'PENDING'""",
                (klaim["found_report_id"], claim_id))
        return status
