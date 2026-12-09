import pytest

from temubalik.services.verification import (
    ServiceError,
    buat_klaim,
    lihat_klaim,
    verifikasi_klaim,
)

BUKTI = "Ada goresan di bagian bawah"


def test_buat_klaim(conn):
    claim = buat_klaim(conn, 1, 2, 3, BUKTI)
    assert lihat_klaim(conn, claim, 2)["status"] == "PENDING"


def test_klaim_sendiri(conn):
    with pytest.raises(ServiceError):
        buat_klaim(conn, 1, 2, 2, BUKTI)


def test_bukti_pendek(conn):
    with pytest.raises(ServiceError):
        buat_klaim(conn, 1, 2, 3, "abc")


def test_duplikat(conn):
    buat_klaim(conn, 1, 2, 3, BUKTI)
    with pytest.raises(ServiceError):
        buat_klaim(conn, 1, 2, 3, BUKTI)


def test_otorisasi(conn):
    claim = buat_klaim(conn, 1, 2, 3, BUKTI)
    with pytest.raises(ServiceError):
        verifikasi_klaim(conn, claim, 2, True)
    with pytest.raises(ServiceError):
        lihat_klaim(conn, claim, 999)
    assert lihat_klaim(conn, claim, 3)["status"] == "PENDING"


def test_tolak(conn):
    claim = buat_klaim(conn, 1, 2, 3, BUKTI)
    assert verifikasi_klaim(conn, claim, 3, False) == "REJECTED"
    with pytest.raises(ServiceError):
        verifikasi_klaim(conn, claim, 3, True)


def test_satu_pemenang(conn):
    a = buat_klaim(conn, 1, 2, 3, BUKTI)
    b = buat_klaim(conn, 1, 4, 3, BUKTI)
    assert verifikasi_klaim(conn, a, 3, True) == "APPROVED"
    assert lihat_klaim(conn, b, 4)["status"] == "REJECTED"
    with pytest.raises(ServiceError):
        verifikasi_klaim(conn, b, 3, True)
    with pytest.raises(ServiceError):
        buat_klaim(conn, 1, 5, 3, BUKTI)
