"""QR sekali pakai + konfirmasi dua pihak untuk klaim yang sudah disetujui."""
import hashlib
import hmac
import io
import secrets
import time
from .verification import ServiceError, _klaim, transaksi


def _hash(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _handover(conn, claim_id):
    cur = conn.execute("SELECT * FROM service_handovers WHERE claim_id = ?", (claim_id,))
    row = cur.fetchone()
    if row is None:
        raise ServiceError("Token belum dibuat")
    return dict(zip([d[0] for d in cur.description], row))


def buat_token(conn, claim_id, finder_id, ttl=300):
    """Penemu mendapat token mentah satu kali; penerbitan ulang membatalkan token lama."""
    if type(ttl) is not int or not 1 <= ttl <= 900:
        raise ServiceError("TTL harus 1–900 detik")
    with transaksi(conn):
        klaim = _klaim(conn, claim_id)
        if klaim["finder_id"] != finder_id or klaim["status"] != "APPROVED":
            raise ServiceError("Token hanya dapat dibuat penemu untuk klaim APPROVED")
        row = conn.execute("SELECT claimant_confirmed_at FROM service_handovers WHERE claim_id = ?",
                           (claim_id,)).fetchone()
        if row is not None and row[0] is not None:
            raise ServiceError("Penerima sudah mengonfirmasi")
        token = secrets.token_urlsafe(32)
        expires_at = int(time.time()) + ttl
        conn.execute("""INSERT INTO service_handovers (claim_id, token_hash, expires_at)
            VALUES (?, ?, ?) ON CONFLICT(claim_id) DO UPDATE SET
            token_hash = excluded.token_hash, expires_at = excluded.expires_at""",
            (claim_id, _hash(token), expires_at))
        return {"token": token, "expires_at": expires_at}


def buat_qr_png(token):
    """Bytes PNG untuk respons HTTP image/png; QR hanya berisi token, bukan URL/PII."""
    import qrcode
    if not isinstance(token, str) or not token or len(token) > 128:
        raise ServiceError("Token tidak valid")
    buffer = io.BytesIO()
    qrcode.make(token).save(buffer, format="PNG")
    return buffer.getvalue()


def konfirmasi_penerima(conn, claim_id, claimant_id, token):
    """Pemilik klaim memasukkan hasil scan QR; token langsung habis terpakai."""
    if not isinstance(token, str) or not token or len(token) > 128:
        raise ServiceError("Token tidak valid")
    with transaksi(conn):
        klaim = _klaim(conn, claim_id)
        if klaim["claimant_id"] != claimant_id or klaim["status"] != "APPROVED":
            raise ServiceError("Penerima tidak berhak mengonfirmasi klaim ini")
        data = _handover(conn, claim_id)
        if data["claimant_confirmed_at"] is not None:
            raise ServiceError("Token sudah digunakan")
        now = int(time.time())
        if now >= data["expires_at"]:
            raise ServiceError("Token kedaluwarsa")
        if not hmac.compare_digest(_hash(token), data["token_hash"]):
            raise ServiceError("Token tidak valid")
        conn.execute("UPDATE service_handovers SET claimant_confirmed_at = ? WHERE claim_id = ?",
                     (now, claim_id))
        return "WAITING_FINDER"


def konfirmasi_penemu(conn, claim_id, finder_id, on_complete=None):
    """Penemu konfirmasi setelah penerima. Hook opsional untuk update laporan atomik.

    Hook menerima (conn, found_report_id) dan tidak boleh commit/rollback.
    """
    with transaksi(conn):
        klaim = _klaim(conn, claim_id)
        if klaim["finder_id"] != finder_id or klaim["status"] != "APPROVED":
            raise ServiceError("Penemu tidak berhak mengonfirmasi klaim ini")
        data = _handover(conn, claim_id)
        if data["claimant_confirmed_at"] is None:
            raise ServiceError("Penerima belum mengonfirmasi")
        conn.execute("UPDATE service_handovers SET finder_confirmed_at = ? WHERE claim_id = ?",
                     (int(time.time()), claim_id))
        conn.execute("UPDATE service_claims SET status = 'COMPLETED' WHERE id = ?", (claim_id,))
        if on_complete is not None:
            on_complete(conn, klaim["found_report_id"])
        return "COMPLETED"
