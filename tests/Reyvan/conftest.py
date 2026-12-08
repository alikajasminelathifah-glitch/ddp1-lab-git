
import sqlite3
import pytest

from temubalik.services.verification import (
    init_schema,
    buat_klaim,
    verifikasi_klaim
)


@pytest.fixture
def conn():
    db = sqlite3.connect(":memory:")
    init_schema(db)
    yield db
    db.close()


@pytest.fixture
def approved(conn):
    claim_id = buat_klaim(
        conn,
        1,
        2,
        3,
        "Dompet memiliki goresan khusus"
    )
    verifikasi_klaim(conn, claim_id, 3, True)
    return claim_id
