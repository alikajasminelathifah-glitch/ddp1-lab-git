"""Blueprint pengajuan dan verifikasi klaim (penghubung web untuk services/verification.py)."""

from __future__ import annotations

import sqlite3
from typing import Any

from flask import (
    Blueprint,
    Response,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from temubalik.db import get_db, transaction
from temubalik.items import STATUS_LABELS
from temubalik.services.bridge import (
    CLAIM_STATUS_LABELS,
    INACTIVE_ITEM_STATUSES,
    create_in_app_notification,
    ensure_service_schema,
    unix_ts_to_utc_str,
)
from temubalik.services.verification import (
    ServiceError,
    buat_klaim,
    lihat_klaim,
    verifikasi_klaim,
)
from temubalik.timeutils import utc_now_str

bp = Blueprint("claims", __name__)


def _fetch_item_row(conn: sqlite3.Connection, item_id: int) -> sqlite3.Row | None:
    """Mengambil detail laporan barang beserta nama pelapornya."""
    return conn.execute(
        """
        SELECT
            items.id,
            items.reporter_id,
            items.report_type,
            items.title,
            items.category,
            items.color,
            items.brand,
            items.description_public,
            items.private_clue,
            items.location_zone,
            items.location_detail_private,
            items.event_at,
            items.status,
            users.name AS reporter_name
        FROM items
        JOIN users ON users.id = items.reporter_id
        WHERE items.id = ?
        """,
        (item_id,),
    ).fetchone()


@bp.get("/claims")
@login_required
def list_claims() -> str:
    """Menampilkan daftar klaim masuk (sebagai penemu) dan klaim yang diajukan pengguna."""
    conn = get_db()
    ensure_service_schema(conn)

    incoming_rows = conn.execute(
        """
        SELECT
            sc.id,
            sc.found_report_id,
            sc.status,
            sc.created_at,
            i.title AS item_title,
            i.location_zone,
            u.name AS claimant_name
        FROM service_claims sc
        JOIN items i ON i.id = sc.found_report_id
        JOIN users u ON u.id = sc.claimant_id
        WHERE sc.finder_id = ?
        ORDER BY sc.id DESC
        """,
        (current_user.id,),
    ).fetchall()

    outgoing_rows = conn.execute(
        """
        SELECT
            sc.id,
            sc.found_report_id,
            sc.status,
            sc.created_at,
            i.title AS item_title,
            i.location_zone,
            u.name AS finder_name
        FROM service_claims sc
        JOIN items i ON i.id = sc.found_report_id
        JOIN users u ON u.id = sc.finder_id
        WHERE sc.claimant_id = ?
        ORDER BY sc.id DESC
        """,
        (current_user.id,),
    ).fetchall()

    incoming = [
        {
            "id": int(r["id"]),
            "found_report_id": int(r["found_report_id"]),
            "status": str(r["status"]),
            "status_label": CLAIM_STATUS_LABELS.get(str(r["status"]), str(r["status"])),
            "created_at_utc": unix_ts_to_utc_str(int(r["created_at"])),
            "item_title": str(r["item_title"]),
            "location_zone": str(r["location_zone"]),
            "other_party_name": str(r["claimant_name"]),
        }
        for r in incoming_rows
    ]

    outgoing = [
        {
            "id": int(r["id"]),
            "found_report_id": int(r["found_report_id"]),
            "status": str(r["status"]),
            "status_label": CLAIM_STATUS_LABELS.get(str(r["status"]), str(r["status"])),
            "created_at_utc": unix_ts_to_utc_str(int(r["created_at"])),
            "item_title": str(r["item_title"]),
            "location_zone": str(r["location_zone"]),
            "other_party_name": str(r["finder_name"]),
        }
        for r in outgoing_rows
    ]

    return render_template(
        "claims/list.html",
        incoming_claims=incoming,
        outgoing_claims=outgoing,
    )


@bp.route("/claims/new/<int:found_item_id>", methods=["GET", "POST"])
@login_required
def create_claim_view(found_item_id: int) -> str | Response:
    """Formulir pengajuan klaim kepemilikan atas laporan barang temuan."""
    conn = get_db()
    ensure_service_schema(conn)

    item_row = _fetch_item_row(conn, found_item_id)
    if item_row is None or str(item_row["report_type"]) != "found":
        abort(404)

    if int(item_row["reporter_id"]) == int(current_user.id):
        flash("Kamu tidak dapat mengajukan klaim atas laporan temuanmu sendiri.", "warning")
        return redirect(url_for("items.detail", item_id=found_item_id))

    if str(item_row["status"]) in INACTIVE_ITEM_STATUSES:
        flash("Laporan barang ini sudah selesai dan tidak lagi menerima klaim.", "info")
        return redirect(url_for("items.detail", item_id=found_item_id))

    evidence = ""
    error_message: str | None = None

    if request.method == "POST":
        evidence = request.form.get("evidence", "").strip()
        try:
            claim_id = buat_klaim(
                conn,
                found_report_id=found_item_id,
                claimant_id=int(current_user.id),
                finder_id=int(item_row["reporter_id"]),
                bukti=evidence,
            )
        except ServiceError as exc:
            error_message = str(exc)
        else:
            now_utc = utc_now_str()
            with transaction(conn):
                if str(item_row["status"]) in ("active", "matched"):
                    conn.execute(
                        "UPDATE items SET status = 'claim_pending' WHERE id = ?",
                        (found_item_id,),
                    )
                    conn.execute(
                        """
                        INSERT INTO status_logs (
                            entity_type, entity_id, old_status, new_status,
                            changed_by, note, created_at
                        )
                        VALUES ('item', ?, ?, 'claim_pending', ?, ?, ?)
                        """,
                        (
                            found_item_id,
                            str(item_row["status"]),
                            current_user.id,
                            f"Klaim #{claim_id} diajukan oleh pemilik.",
                            now_utc,
                        ),
                    )
                create_in_app_notification(
                    conn,
                    user_id=int(item_row["reporter_id"]),
                    title="Ada klaim baru pada barang temuanmu",
                    message=(
                        f"{current_user.name} mengajukan klaim untuk "
                        f"'{item_row['title']}'. Tinjau bukti kepemilikannya."
                    ),
                    target_url=url_for("claims.detail_claim", claim_id=claim_id),
                )

            flash(
                "Klaim kepemilikan berhasil diajukan. Menunggu verifikasi dari penemu.",
                "success",
            )
            return redirect(url_for("claims.detail_claim", claim_id=claim_id))

    # Hanya kolom publik yang dikirim ke template pengajuan klaim
    public_item = {
        "id": int(item_row["id"]),
        "title": str(item_row["title"]),
        "category": str(item_row["category"]),
        "color": str(item_row["color"]),
        "brand": item_row["brand"],
        "description_public": str(item_row["description_public"]),
        "location_zone": str(item_row["location_zone"]),
        "event_at": str(item_row["event_at"]),
        "reporter_name": str(item_row["reporter_name"]),
    }

    return render_template(
        "claims/new.html",
        item=public_item,
        evidence=evidence,
        error_message=error_message,
    )


@bp.get("/claims/<int:claim_id>")
@login_required
def detail_claim(claim_id: int) -> str:
    """Menampilkan detail klaim secara privat hanya untuk pengklaim dan penemu."""
    conn = get_db()
    ensure_service_schema(conn)

    try:
        claim = lihat_klaim(conn, claim_id, int(current_user.id))
    except ServiceError as exc:
        if "tidak ditemukan" in str(exc).lower():
            abort(404)
        abort(403)

    item_row = _fetch_item_row(conn, int(claim["found_report_id"]))
    if item_row is None:
        abort(404)

    claimant_row = conn.execute(
        "SELECT name FROM users WHERE id = ?", (claim["claimant_id"],)
    ).fetchone()
    finder_row = conn.execute(
        "SELECT name FROM users WHERE id = ?", (claim["finder_id"],)
    ).fetchone()

    is_finder = int(current_user.id) == int(claim["finder_id"])
    is_claimant = int(current_user.id) == int(claim["claimant_id"])

    public_item = {
        "id": int(item_row["id"]),
        "title": str(item_row["title"]),
        "category": str(item_row["category"]),
        "color": str(item_row["color"]),
        "brand": item_row["brand"],
        "description_public": str(item_row["description_public"]),
        "location_zone": str(item_row["location_zone"]),
        "event_at": str(item_row["event_at"]),
        "status": str(item_row["status"]),
    }

    # Ciri rahasia penemu HANYA dikirim ke penemu sebagai pembanding bukti
    finder_private_clue: dict[str, str | None] | None = None
    if is_finder:
        finder_private_clue = {
            "private_clue": item_row["private_clue"],
            "location_detail_private": item_row["location_detail_private"],
        }

    claim_view: dict[str, Any] = {
        "id": int(claim["id"]),
        "status": str(claim["status"]),
        "status_label": CLAIM_STATUS_LABELS.get(
            str(claim["status"]), str(claim["status"])
        ),
        "evidence": str(claim["evidence"]),
        "created_at_utc": unix_ts_to_utc_str(int(claim["created_at"])),
        "claimant_name": str(claimant_row["name"]) if claimant_row else "Pengguna",
        "finder_name": str(finder_row["name"]) if finder_row else "Penemu",
    }

    return render_template(
        "claims/detail.html",
        claim=claim_view,
        item=public_item,
        is_finder=is_finder,
        is_claimant=is_claimant,
        finder_private_clue=finder_private_clue,
        status_labels=STATUS_LABELS,
    )


@bp.post("/claims/<int:claim_id>/review")
@login_required
def review_claim_view(claim_id: int) -> Response:
    """Menyetujui atau menolak klaim secara manual oleh penemu."""
    conn = get_db()
    ensure_service_schema(conn)

    decision = request.form.get("decision", "").strip().lower()
    if decision not in ("approve", "reject"):
        flash("Pilihan keputusan tidak valid.", "error")
        return redirect(url_for("claims.detail_claim", claim_id=claim_id))

    approve = decision == "approve"
    try:
        new_status = verifikasi_klaim(conn, claim_id, int(current_user.id), approve)
    except ServiceError as exc:
        msg = str(exc)
        if "tidak ditemukan" in msg.lower():
            abort(404)
        if "hanya penemu" in msg.lower():
            abort(403)
        flash(msg, "error")
        return redirect(url_for("claims.detail_claim", claim_id=claim_id))

    claim = lihat_klaim(conn, claim_id, int(current_user.id))
    found_item_id = int(claim["found_report_id"])
    item_row = _fetch_item_row(conn, found_item_id)
    now_utc = utc_now_str()

    with transaction(conn):
        if item_row is not None and new_status == "APPROVED":
            conn.execute(
                "UPDATE items SET status = 'reserved' WHERE id = ?",
                (found_item_id,),
            )
            conn.execute(
                """
                INSERT INTO status_logs (
                    entity_type, entity_id, old_status, new_status,
                    changed_by, note, created_at
                )
                VALUES ('item', ?, ?, 'reserved', ?, ?, ?)
                """,
                (
                    found_item_id,
                    str(item_row["status"]),
                    current_user.id,
                    f"Klaim #{claim_id} disetujui penemu; menunggu serah terima QR.",
                    now_utc,
                ),
            )

        if new_status == "APPROVED":
            create_in_app_notification(
                conn,
                user_id=int(claim["claimant_id"]),
                title="Klaim barangmu disetujui",
                message=(
                    "Penemu menyetujui bukti kepemilikanmu. "
                    "Buka halaman serah terima untuk memindai QR saat bertemu."
                ),
                target_url=url_for("handoffs.detail_handoff", claim_id=claim_id),
            )
        else:
            create_in_app_notification(
                conn,
                user_id=int(claim["claimant_id"]),
                title="Klaim barang belum disetujui",
                message=(
                    "Bukti yang dikirim belum cocok dengan ciri khusus barang. "
                    "Periksa kembali kandidat lain di halaman Kecocokan."
                ),
                target_url=url_for("claims.detail_claim", claim_id=claim_id),
            )

    if new_status == "APPROVED":
        flash(
            "Klaim disetujui. Lanjutkan dengan menerbitkan QR serah terima saat bertemu pemilik.",
            "success",
        )
        return redirect(url_for("handoffs.detail_handoff", claim_id=claim_id))

    flash("Klaim telah ditolak dan pelapor sudah diberi tahu.", "info")
    return redirect(url_for("claims.detail_claim", claim_id=claim_id))
