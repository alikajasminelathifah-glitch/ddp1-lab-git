import pytest
from temubalik.services.verification import ServiceError, buat_klaim, lihat_klaim
from temubalik.services.handover import buat_token, buat_qr_png, konfirmasi_penerima, konfirmasi_penemu

def test_alur_lengkap(conn, approved):
    token = buat_token(conn, approved, 3)["token"]
    assert konfirmasi_penerima(conn, approved, 2, token) == "WAITING_FINDER"
    assert lihat_klaim(conn, approved, 2)["status"] == "APPROVED"
    assert konfirmasi_penemu(conn, approved, 3) == "COMPLETED"
    assert lihat_klaim(conn, approved, 2)["status"] == "COMPLETED"


def test_token_hash_dan_qr(conn, approved):
    token = buat_token(conn, approved, 3)["token"]
    stored = conn.execute("SELECT token_hash FROM service_handovers").fetchone()[0]
    assert stored != token and len(stored) == 64
    assert buat_qr_png(token).startswith(b"\x89PNG\r\n\x1a\n")


def test_token_kedaluwarsa(conn, approved, monkeypatch):
    monkeypatch.setattr("temubalik.services.handover.time.time", lambda: 100)
    token = buat_token(conn, approved, 3, ttl=5)["token"]
    monkeypatch.setattr("temubalik.services.handover.time.time", lambda: 105)
    with pytest.raises(ServiceError, match="kedaluwarsa"):
        konfirmasi_penerima(conn, approved, 2, token)


def test_token_salah(conn, approved):
    buat_token(conn, approved, 3)
    with pytest.raises(ServiceError):
        konfirmasi_penerima(conn, approved, 2, "token-palsu")


def test_replay(conn, approved):
    token = buat_token(conn, approved, 3)["token"]
    konfirmasi_penerima(conn, approved, 2, token)
    with pytest.raises(ServiceError, match="digunakan"):
        konfirmasi_penerima(conn, approved, 2, token)
    with pytest.raises(ServiceError):
        buat_token(conn, approved, 3)


def test_token_baru_membatalkan_lama(conn, approved):
    lama = buat_token(conn, approved, 3)["token"]
    baru = buat_token(conn, approved, 3)["token"]
    with pytest.raises(ServiceError):
        konfirmasi_penerima(conn, approved, 2, lama)
    assert konfirmasi_penerima(conn, approved, 2, baru) == "WAITING_FINDER"


def test_bukan_penemu(conn, approved):
    with pytest.raises(ServiceError):
        buat_token(conn, approved, 2)
    with pytest.raises(ServiceError):
        konfirmasi_penemu(conn, approved, 2)


def test_bukan_penerima(conn, approved):
    token = buat_token(conn, approved, 3)["token"]
    with pytest.raises(ServiceError):
        konfirmasi_penerima(conn, approved, 99, token)


def test_tidak_boleh_final_sebelum_scan(conn, approved):
    buat_token(conn, approved, 3)
    with pytest.raises(ServiceError):
        konfirmasi_penemu(conn, approved, 3)


def test_pending_tidak_bisa_buat_qr(conn):
    claim = buat_klaim(conn, 1, 2, 3, "Bukti barang milik saya")
    with pytest.raises(ServiceError):
        buat_token(conn, claim, 3)


def test_hook_atomik(conn, approved):
    conn.execute("CREATE TABLE contoh_laporan (id INTEGER, status TEXT)")
    conn.execute("INSERT INTO contoh_laporan VALUES (1, 'OPEN')")
    conn.commit()
    token = buat_token(conn, approved, 3)["token"]
    konfirmasi_penerima(conn, approved, 2, token)
    def gagal(db, report_id):
        db.execute("UPDATE contoh_laporan SET status = 'CLOSED' WHERE id = ?", (report_id,))
        raise RuntimeError("simulasi kegagalan")
    with pytest.raises(RuntimeError):
        konfirmasi_penemu(conn, approved, 3, gagal)
    assert lihat_klaim(conn, approved, 2)["status"] == "APPROVED"
    assert conn.execute("SELECT status FROM contoh_laporan").fetchone()[0] == "OPEN"
    def sukses(db, report_id):
        db.execute("UPDATE contoh_laporan SET status = 'CLOSED' WHERE id = ?", (report_id,))
    assert konfirmasi_penemu(conn, approved, 3, sukses) == "COMPLETED"
    assert conn.execute("SELECT status FROM contoh_laporan").fetchone()[0] == "CLOSED"
