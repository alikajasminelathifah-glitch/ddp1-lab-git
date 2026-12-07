"""Blueprint utama: halaman landing (mode Persuade) dan dashboard awal (mode Operate)."""

from __future__ import annotations

from flask import Blueprint, render_template
from flask_login import current_user, login_required

from temubalik.db import get_db

bp = Blueprint("main", __name__)


@bp.get("/")
def index() -> str:
    """Halaman utama dengan pesan fokus dan dua tombol aksi jelas."""
    return render_template("index.html")


@bp.get("/dashboard")
@login_required
def dashboard() -> str:
    """Ringkasan aktivitas milik pengguna yang sedang login."""
    conn = get_db()
    item_counts = conn.execute(
        """
        SELECT
            SUM(CASE WHEN report_type = 'lost' THEN 1 ELSE 0 END) AS lost_total,
            SUM(CASE WHEN report_type = 'found' THEN 1 ELSE 0 END) AS found_total
        FROM items
        WHERE reporter_id = ?
        """,
        (current_user.id,),
    ).fetchone()

    unread_row = conn.execute(
        "SELECT COUNT(*) AS total FROM notifications WHERE user_id = ? AND is_read = 0",
        (current_user.id,),
    ).fetchone()

    summary = {
        "lost_total": int(item_counts["lost_total"] or 0),
        "found_total": int(item_counts["found_total"] or 0),
        "unread_notifications": int(unread_row["total"] or 0),
    }
    return render_template("dashboard.html", summary=summary)
