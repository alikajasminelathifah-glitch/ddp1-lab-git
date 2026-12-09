"""Pengujian batas input, transisi klaim, dan isolasi token antar-klaim."""

import pytest

from temubalik.services import handover
from temubalik.services.handover import (
    buat_qr_png,
    buat_token,
    konfirmasi_penerima,
    konfirmasi_penemu,
)
from temubalik.services.verification import (
    ServiceError,
    buat_klaim,
    lihat_klaim,
    verifikasi_klaim,
)

BUKTI = "Ada goresan di bagian bawah"


@pytest.mark.parametrize("ids", [(0, 2, 3), (1, -2, 3), (1, 2, "3"), (True, 2, 3)])
def test_id_klaim_invalid_tidak_menyimpan_data(conn, ids):
    with pytest.raises(ServiceError, match="ID tidak valid"):
        buat_klaim(conn, *ids, BUKTI)
    assert conn.execute("SELECT COUNT(*) FROM service_claims").fetchone()[0] == 0


@pytest.mark.parametrize("bukti", [None, " " * 20, "x" * 9, "x" * 2001])
def test_bukti_invalid_tidak_menyimpan_data(conn, bukti):
    with pytest.raises(ServiceError, match="Bukti"):
        buat_klaim(conn, 1, 2, 3, bukti)
    assert conn.execute("SELECT COUNT(*) FROM service_claims").fetchone()[0] == 0


@pytest.mark.parametrize("panjang", [10, 2000])
def test_batas_bukti_dan_trim(conn, panjang):
    bukti = "x" * panjang
    claim = buat_klaim(conn, 1, 2, 3, f"  {bukti}  ")
    assert lihat_klaim(conn, claim, 2)["evidence"] == bukti


@pytest.mark.parametrize("keputusan", [1, "True", None])
def test_keputusan_bukan_boolean(conn, keputusan):
    claim = buat_klaim(conn, 1, 2, 3, BUKTI)
    with pytest.raises(ServiceError, match="boolean"):
        verifikasi_klaim(conn, claim, 3, keputusan)
    assert lihat_klaim(conn, claim, 2)["status"] == "PENDING"


def test_klaim_tidak_ada(conn):
    with pytest.raises(ServiceError, match="tidak ditemukan"):
        lihat_klaim(conn, 999, 2)
    with pytest.raises(ServiceError, match="tidak ditemukan"):
        verifikasi_klaim(conn, 999, 3, True)


def test_klaim_ditolak_boleh_diajukan_ulang(conn):
    lama = buat_klaim(conn, 1, 2, 3, BUKTI)
    verifikasi_klaim(conn, lama, 3, False)
    baru = buat_klaim(conn, 1, 2, 3, BUKTI)
    assert lama != baru
    assert lihat_klaim(conn, lama, 2)["status"] == "REJECTED"
    assert lihat_klaim(conn, baru, 2)["status"] == "PENDING"


def test_barang_berbeda_dapat_memiliki_pemenang_masing_masing(conn):
    a = buat_klaim(conn, 1, 2, 3, BUKTI)
    b = buat_klaim(conn, 4, 2, 3, BUKTI)
    assert verifikasi_klaim(conn, a, 3, True) == "APPROVED"
    assert verifikasi_klaim(conn, b, 3, True) == "APPROVED"


@pytest.mark.parametrize("ttl", [0, -1, 901, True, 1.5, "5"])
def test_ttl_invalid_tidak_membuat_token(conn, approved, ttl):
    with pytest.raises(ServiceError, match="TTL"):
        buat_token(conn, approved, 3, ttl=ttl)
    assert conn.execute("SELECT COUNT(*) FROM service_handovers").fetchone()[0] == 0


@pytest.mark.parametrize("ttl", [1, 900])
def test_batas_ttl_valid(conn, approved, monkeypatch, ttl):
    monkeypatch.setattr(handover.time, "time", lambda: 100)
    hasil = buat_token(conn, approved, 3, ttl=ttl)
    assert hasil["expires_at"] == 100 + ttl


@pytest.mark.parametrize("token", [None, "", 123, "x" * 129])
def test_format_token_invalid(conn, approved, token):
    asli = buat_token(conn, approved, 3)["token"]
    with pytest.raises(ServiceError, match="Token tidak valid"):
        buat_qr_png(token)
    with pytest.raises(ServiceError, match="Token tidak valid"):
        konfirmasi_penerima(conn, approved, 2, token)
    # Percobaan gagal tidak boleh menghabiskan token asli.
    assert konfirmasi_penerima(conn, approved, 2, asli) == "WAITING_FINDER"


def test_scan_sebelum_token_dibuat(conn, approved):
    with pytest.raises(ServiceError, match="Token belum dibuat"):
        konfirmasi_penerima(conn, approved, 2, "token-tidak-ada")
    assert lihat_klaim(conn, approved, 2)["status"] == "APPROVED"


def test_token_salah_klaim_tidak_bisa_dipakai(conn, approved):
    lain = buat_klaim(conn, 4, 2, 3, BUKTI)
    verifikasi_klaim(conn, lain, 3, True)
    token_a = buat_token(conn, approved, 3)["token"]
    token_b = buat_token(conn, lain, 3)["token"]
    with pytest.raises(ServiceError, match="Token tidak valid"):
        konfirmasi_penerima(conn, lain, 2, token_a)
    assert konfirmasi_penerima(conn, lain, 2, token_b) == "WAITING_FINDER"
    assert konfirmasi_penerima(conn, approved, 2, token_a) == "WAITING_FINDER"


def test_token_valid_satu_detik_sebelum_expired(conn, approved, monkeypatch):
    monkeypatch.setattr(handover.time, "time", lambda: 100)
    token = buat_token(conn, approved, 3, ttl=5)["token"]
    monkeypatch.setattr(handover.time, "time", lambda: 104)
    assert konfirmasi_penerima(conn, approved, 2, token) == "WAITING_FINDER"
    # TTL hanya berlaku untuk scan pertama, bukan konfirmasi akhir penemu.
    monkeypatch.setattr(handover.time, "time", lambda: 106)
    assert konfirmasi_penemu(conn, approved, 3) == "COMPLETED"


def test_token_kedaluwarsa_bisa_diperbarui(conn, approved, monkeypatch):
    monkeypatch.setattr(handover.time, "time", lambda: 100)
    lama = buat_token(conn, approved, 3, ttl=5)["token"]
    monkeypatch.setattr(handover.time, "time", lambda: 105)
    with pytest.raises(ServiceError, match="kedaluwarsa"):
        konfirmasi_penerima(conn, approved, 2, lama)
    baru = buat_token(conn, approved, 3)["token"]
    with pytest.raises(ServiceError, match="Token tidak valid"):
        konfirmasi_penerima(conn, approved, 2, lama)
    assert konfirmasi_penerima(conn, approved, 2, baru) == "WAITING_FINDER"


def test_klaim_rejected_tidak_bisa_membuat_token(conn):
    claim = buat_klaim(conn, 1, 2, 3, BUKTI)
    verifikasi_klaim(conn, claim, 3, False)
    with pytest.raises(ServiceError, match="APPROVED"):
        buat_token(conn, claim, 3)
    assert lihat_klaim(conn, claim, 2)["status"] == "REJECTED"


def test_completed_tidak_bisa_diulang(conn, approved):
    token = buat_token(conn, approved, 3)["token"]
    konfirmasi_penerima(conn, approved, 2, token)
    konfirmasi_penemu(conn, approved, 3)
    with pytest.raises(ServiceError):
        konfirmasi_penemu(conn, approved, 3)
    with pytest.raises(ServiceError):
        buat_token(conn, approved, 3)
    with pytest.raises(ServiceError):
        konfirmasi_penerima(conn, approved, 2, token)
    with pytest.raises(ServiceError):
        buat_klaim(conn, 1, 4, 3, BUKTI)
    assert lihat_klaim(conn, approved, 2)["status"] == "COMPLETED"
