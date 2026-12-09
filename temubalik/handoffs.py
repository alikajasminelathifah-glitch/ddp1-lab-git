"""Blueprint serah terima QR sekali pakai & konfirmasi ganda (services/handover.py)."""

from __future__ import annotations

import base64
import sqlite3
import time
from typing import Any

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from temubalik.db import get_db
from temubalik.services.bridge import (
    CLAIM_STATUS_LABELS,
    create_in_app_notification,
    ensure_service_schema,
    unix_ts_to_utc_str,
)
from temubalik.services.handover import (
    buat_qr_png,
    buat_token,
    konfirmasi_penemu,
    konfirmasi_penerima,
)
from temubalik.services.discord_webhook import notify_discord_handover_completed
from temubalik.services.verification import ServiceError, lihat_klaim
from temubalik.timeutils import utc_now_str

bp = Blueprint("handoffs", __name__)

QR_TTL_SECONDS = 180  # 3 menit sesuai spesifikasi keamanan serah terima


def _load_handoff_context(
    conn: sqlite3.Connection,
    claim_id: int,
    issued_qr: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Mengambil seluruh state serah terima untuk ditampilkan satu-tugas-per-layar."""
    try:
        claim = lihat_klaim(conn, claim_id, int(current_user.id))
    except ServiceError as exc:
        if "tidak ditemukan" in str(exc).lower():
            abort(404)
        abort(403)

    if claim["status"] not in ("APPROVED", "COMPLETED"):
        abort(403)

    item_row = conn.execute(
        """
        SELECT id, title, category, color, location_zone, status
        FROM items
        WHERE id = ?
        """,
        (claim["found_report_id"],),
    ).fetchone()
    if item_row is None:
        abort(404)

    claimant_row = conn.execute(
        "SELECT name FROM users WHERE id = ?", (claim["claimant_id"],)
    ).fetchone()
    finder_row = conn.execute(
        "SELECT name FROM users WHERE id = ?", (claim["finder_id"],)
    ).fetchone()

    handover_row = conn.execute(
        """
        SELECT expires_at, claimant_confirmed_at, finder_confirmed_at
        FROM service_handovers
        WHERE claim_id = ?
        """,
        (claim_id,),
    ).fetchone()

    now_ts = int(time.time())
    if claim["status"] == "COMPLETED":
        stage = "completed"
    elif handover_row is None:
        stage = "no_token"
    elif handover_row["claimant_confirmed_at"] is not None:
        stage = "waiting_finder"
    elif now_ts >= int(handover_row["expires_at"]):
        stage = "token_expired"
    else:
        stage = "token_active"

    expires_at = int(handover_row["expires_at"]) if handover_row is not None else None
    remaining_seconds = max(0, expires_at - now_ts) if expires_at is not None else 0

    return {
        "claim": {
            "id": int(claim["id"]),
            "status": str(claim["status"]),
            "status_label": CLAIM_STATUS_LABELS.get(
                str(claim["status"]), str(claim["status"])
            ),
            "claimant_name": str(claimant_row["name"]) if claimant_row else "Pemilik",
            "finder_name": str(finder_row["name"]) if finder_row else "Penemu",
        },
        "item": item_row,
        "is_finder": int(current_user.id) == int(claim["finder_id"]),
        "is_claimant": int(current_user.id) == int(claim["claimant_id"]),
        "stage": stage,
        "expires_at": expires_at,
        "expires_at_utc": unix_ts_to_utc_str(expires_at),
        "remaining_seconds": remaining_seconds,
        "claimant_confirmed_utc": unix_ts_to_utc_str(
            handover_row["claimant_confirmed_at"] if handover_row else None
        ),
        "finder_confirmed_utc": unix_ts_to_utc_str(
            handover_row["finder_confirmed_at"] if handover_row else None
        ),
        "issued_qr": issued_qr,
    }


@bp.get("/handoffs/<int:claim_id>")
@login_required
def detail_handoff(claim_id: int) -> Response:
    """Halaman serah terima QR dan konfirmasi dua pihak."""
    conn = get_db()
    ensure_service_schema(conn)
    context = _load_handoff_context(conn, claim_id)
    response = make_response(render_template("handoffs/detail.html", **context))
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@bp.post("/handoffs/<int:claim_id>/qr")
@login_required
def issue_qr_view(claim_id: int) -> Response:
    """Menerbitkan token QR sementara (3 menit) sekali tampil untuk penemu."""
    conn = get_db()
    ensure_service_schema(conn)

    try:
        token_data = buat_token(
            conn,
            claim_id=claim_id,
            finder_id=int(current_user.id),
            ttl=QR_TTL_SECONDS,
        )
        png_bytes = buat_qr_png(token_data["token"])
    except ServiceError as exc:
        msg = str(exc)
        if "tidak ditemukan" in msg.lower():
            abort(404)
        if "hanya dapat dibuat penemu" in msg.lower():
            abort(403)
        flash(msg, "error")
        return redirect(url_for("handoffs.detail_handoff", claim_id=claim_id))

    claim = lihat_klaim(conn, claim_id, int(current_user.id))
    create_in_app_notification(
        conn,
        user_id=int(claim["claimant_id"]),
        title="QR serah terima sudah diterbitkan",
        message=(
            "Penemu telah membuat kode QR sementara (berlaku 3 menit). "
            "Segera pindai atau masukkan kode saat bertemu."
        ),
        target_url=url_for("handoffs.detail_handoff", claim_id=claim_id),
    )

    qr_data_uri = "data:image/png;base64," + base64.b64encode(png_bytes).decode("ascii")
    issued_qr = {
        "token": token_data["token"],
        "expires_at": int(token_data["expires_at"]),
        "qr_data_uri": qr_data_uri,
    }
    context = _load_handoff_context(conn, claim_id, issued_qr=issued_qr)

    response = make_response(render_template("handoffs/detail.html", **context))
    response.headers["Cache-Control"] = "no-store"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@bp.post("/handoffs/<int:claim_id>/confirm-claimant")
@login_required
def confirm_claimant_view(claim_id: int) -> Response:
    """Memverifikasi kode hasil pindai QR dari pemilik barang."""
    conn = get_db()
    ensure_service_schema(conn)

    raw_token = request.form.get("token", "").strip()
    try:
        konfirmasi_penerima(
            conn,
            claim_id=claim_id,
            claimant_id=int(current_user.id),
            token=raw_token,
        )
    except ServiceError as exc:
        msg = str(exc)
        if "tidak ditemukan" in msg.lower():
            abort(404)
        if "tidak berhak" in msg.lower():
            abort(403)
        flash(msg, "error")
        return redirect(url_for("handoffs.detail_handoff", claim_id=claim_id))

    claim = lihat_klaim(conn, claim_id, int(current_user.id))
    create_in_app_notification(
        conn,
        user_id=int(claim["finder_id"]),
        title="Pemilik sudah memverifikasi kode QR",
        message=(
            "Serahkan barang secara langsung, lalu tekan tombol konfirmasi "
            "untuk menyelesaikan serah terima."
        ),
        target_url=url_for("handoffs.detail_handoff", claim_id=claim_id),
    )

    flash(
        "Kode QR valid! Sekarang minta penemu menekan tombol konfirmasi akhir setelah barang diterima.",
        "success",
    )
    return redirect(url_for("handoffs.detail_handoff", claim_id=claim_id))


@bp.post("/handoffs/<int:claim_id>/confirm-finder")
@login_required
def confirm_finder_view(claim_id: int) -> Response:
    """Konfirmasi akhir oleh penemu yang mengubah status barang menjadi returned secara atomik."""
    conn = get_db()
    ensure_service_schema(conn)

    finder_id = int(current_user.id)

    def _on_complete(tx_conn: sqlite3.Connection, found_report_id: int) -> None:
        now_utc = utc_now_str()
        old_row = tx_conn.execute(
            "SELECT status FROM items WHERE id = ?", (found_report_id,)
        ).fetchone()
        old_status = str(old_row["status"]) if old_row is not None else None
        tx_conn.execute(
            "UPDATE items SET status = 'returned' WHERE id = ?",
            (found_report_id,),
        )
        tx_conn.execute(
            """
            INSERT INTO status_logs (
                entity_type, entity_id, old_status, new_status,
                changed_by, note, created_at
            )
            VALUES ('item', ?, ?, 'returned', ?, ?, ?)
            """,
            (
                found_report_id,
                old_status,
                finder_id,
                f"Serah terima klaim #{claim_id} selesai dikonfirmasi kedua pihak.",
                now_utc,
            ),
        )

    try:
        konfirmasi_penemu(
            conn,
            claim_id=claim_id,
            finder_id=finder_id,
            on_complete=_on_complete,
        )
    except ServiceError as exc:
        msg = str(exc)
        if "tidak ditemukan" in msg.lower():
            abort(404)
        if "tidak berhak" in msg.lower():
            abort(403)
        flash(msg, "error")
        return redirect(url_for("handoffs.detail_handoff", claim_id=claim_id))

    claim = lihat_klaim(conn, claim_id, finder_id)
    create_in_app_notification(
        conn,
        user_id=int(claim["claimant_id"]),
        title="Serah terima barang selesai",
        message="Kedua pihak telah mengonfirmasi. Status barang kini tercatat sudah dikembalikan.",
        target_url=url_for("handoffs.detail_handoff", claim_id=claim_id),
    )

    item_pub = conn.execute(
        "SELECT id, title, category, location_zone FROM items WHERE id = ?",
        (int(claim["found_report_id"]),),
    ).fetchone()
    if item_pub is not None:
        notify_discord_handover_completed(
            item_id=int(item_pub["id"]),
            title=str(item_pub["title"]),
            category=str(item_pub["category"]),
            location_zone=str(item_pub["location_zone"]),
        )

    flash(
        "Serah terima selesai! Status barang kini resmi tercatat sudah dikembalikan.",
        "success",
    )
    return redirect(url_for("handoffs.detail_handoff", claim_id=claim_id))
