"""Blueprint laporan barang: lapor hilang/temuan, daftar, pencarian, filter, detail."""

from __future__ import annotations

import math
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

from temubalik.constants import (
    CAMPUS_ZONES,
    ITEM_CATEGORIES,
    ITEM_COLORS,
    ITEMS_PER_PAGE,
    MAX_BRAND_LEN,
    MAX_CLUE_LEN,
    MAX_DESC_LEN,
    MAX_LOCATION_DETAIL_LEN,
    MAX_TITLE_LEN,
)
from temubalik.db import get_db, transaction
from temubalik.exceptions import ValidationError
from temubalik.services.discord_webhook import notify_discord_new_item
from temubalik.timeutils import (
    utc_now_str,
    utc_str_to_wib_display,
    wib_input_to_utc_str,
)

bp = Blueprint("items", __name__)

STATUS_LABELS: dict[str, str] = {
    "active": "Aktif",
    "matched": "Ada kandidat cocok",
    "claim_pending": "Klaim sedang ditinjau",
    "reserved": "Menunggu serah terima",
    "returned": "Sudah dikembalikan",
    "resolved": "Selesai",
    "closed": "Ditutup",
}

REPORT_TYPE_LABELS: dict[str, str] = {
    "lost": "Barang Hilang",
    "found": "Barang Temuan",
}


def _empty_form_data() -> dict[str, str]:
    """Mengembalikan nilai awal kosong untuk formulir laporan."""
    return {
        "title": "",
        "category": "",
        "color": "",
        "brand": "",
        "description_public": "",
        "private_clue": "",
        "location_zone": "",
        "location_detail_private": "",
        "event_at": "",
    }


def _validate_item_form(
    form_data: dict[str, str],
) -> tuple[dict[str, str | None], dict[str, str]]:
    """Memvalidasi input formulir laporan dan mengembalikan (cleaned_data, errors)."""
    errors: dict[str, str] = {}

    title = form_data["title"]
    if not title:
        errors["title"] = "Judul barang wajib diisi. Contoh: Dompet kulit hitam."
    elif len(title) > MAX_TITLE_LEN:
        errors["title"] = f"Judul terlalu panjang (maksimal {MAX_TITLE_LEN} karakter)."

    category = form_data["category"]
    if category not in ITEM_CATEGORIES:
        errors["category"] = "Pilih salah satu kategori barang dari daftar."

    color = form_data["color"]
    if color not in ITEM_COLORS:
        errors["color"] = "Pilih warna dominan barang dari daftar."

    brand = form_data["brand"]
    if len(brand) > MAX_BRAND_LEN:
        errors["brand"] = f"Nama merek terlalu panjang (maksimal {MAX_BRAND_LEN} karakter)."

    description_public = form_data["description_public"]
    if not description_public:
        errors["description_public"] = (
            "Deskripsi umum wajib diisi agar pengguna lain bisa mengenali barang ini."
        )
    elif len(description_public) > MAX_DESC_LEN:
        errors["description_public"] = (
            f"Deskripsi umum terlalu panjang (maksimal {MAX_DESC_LEN} karakter)."
        )

    private_clue = form_data["private_clue"]
    if len(private_clue) > MAX_CLUE_LEN:
        errors["private_clue"] = (
            f"Ciri rahasia terlalu panjang (maksimal {MAX_CLUE_LEN} karakter)."
        )

    location_zone = form_data["location_zone"]
    if location_zone not in CAMPUS_ZONES:
        errors["location_zone"] = "Pilih area kampus dari daftar lokasi yang tersedia."

    location_detail_private = form_data["location_detail_private"]
    if len(location_detail_private) > MAX_LOCATION_DETAIL_LEN:
        errors["location_detail_private"] = (
            f"Detail lokasi privat terlalu panjang (maksimal {MAX_LOCATION_DETAIL_LEN} karakter)."
        )

    event_at_utc: str | None = None
    try:
        event_at_utc = wib_input_to_utc_str(form_data["event_at"])
    except ValidationError as exc:
        errors["event_at"] = str(exc)

    cleaned: dict[str, str | None] = {
        "title": title,
        "category": category,
        "color": color,
        "brand": brand or None,
        "description_public": description_public,
        "private_clue": private_clue or None,
        "location_zone": location_zone,
        "location_detail_private": location_detail_private or None,
        "event_at": event_at_utc,
    }
    return cleaned, errors


def _trigger_matching_if_available(conn: sqlite3.Connection, item_id: int) -> int:
    """Menjalankan pencocokan otomatis jika modul matcher (M3) sudah terpasang.

    Dengan pola ini, M2 tetap berjalan mandiri sebelum Anggota B menggabungkan
    Milestone 3, lalu otomatis aktif begitu temubalik/services/matcher.py tersedia.
    """
    try:
        from temubalik.services.matcher import run_matching_for_item
    except ImportError:
        return 0

    matched_ids = run_matching_for_item(conn, item_id)
    return len(matched_ids)


def _handle_report(report_type: str) -> str | Response:
    """Menangani GET/POST formulir laporan kehilangan ('lost') atau temuan ('found')."""
    form_data = _empty_form_data()
    errors: dict[str, str] = {}

    if request.method == "POST":
        form_data = {
            key: request.form.get(key, "").strip() for key in form_data
        }
        cleaned, errors = _validate_item_form(form_data)

        if not errors:
            now_utc = utc_now_str()
            conn = get_db()
            with transaction(conn):
                cursor = conn.execute(
                    """
                    INSERT INTO items (
                        reporter_id, report_type, title, category, color, brand,
                        description_public, private_clue, location_zone,
                        location_detail_private, event_at, status, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active', ?)
                    """,
                    (
                        current_user.id,
                        report_type,
                        cleaned["title"],
                        cleaned["category"],
                        cleaned["color"],
                        cleaned["brand"],
                        cleaned["description_public"],
                        cleaned["private_clue"],
                        cleaned["location_zone"],
                        cleaned["location_detail_private"],
                        cleaned["event_at"],
                        now_utc,
                    ),
                )
                item_id = int(cursor.lastrowid)
                conn.execute(
                    """
                    INSERT INTO status_logs (
                        entity_type, entity_id, old_status, new_status,
                        changed_by, note, created_at
                    )
                    VALUES ('item', ?, NULL, 'active', ?, ?, ?)
                    """,
                    (
                        item_id,
                        current_user.id,
                        f"Laporan {report_type} dibuat.",
                        now_utc,
                    ),
                )

            match_count = _trigger_matching_if_available(conn, item_id)
            notify_discord_new_item(
                item_id=item_id,
                report_type=report_type,
                title=str(cleaned["title"] or ""),
                category=str(cleaned["category"] or ""),
                color=str(cleaned["color"] or ""),
                brand=cleaned["brand"],
                location_zone=str(cleaned["location_zone"] or ""),
                description_public=str(cleaned["description_public"] or ""),
                event_at_wib=utc_str_to_wib_display(cleaned["event_at"]),
                match_count=match_count,
            )
            label = "kehilangan" if report_type == "lost" else "penemuan"
            if match_count > 0:
                flash(
                    f"Laporan {label} berhasil disimpan dan ditemukan {match_count} "
                    "kandidat yang mirip. Periksa halaman Kecocokan.",
                    "success",
                )
            else:
                flash(
                    f"Laporan {label} berhasil disimpan. Sistem akan mencocokkannya "
                    "saat ada laporan pasangan yang relevan.",
                    "success",
                )
            return redirect(url_for("items.detail", item_id=item_id))

    return render_template(
        "items/report_form.html",
        report_type=report_type,
        form_data=form_data,
        errors=errors,
        categories=ITEM_CATEGORIES,
        colors=ITEM_COLORS,
        campus_zones=CAMPUS_ZONES,
    )


@bp.route("/report/lost", methods=["GET", "POST"])
@login_required
def report_lost() -> str | Response:
    """Formulir dan penyimpanan laporan barang hilang."""
    return _handle_report("lost")


@bp.route("/report/found", methods=["GET", "POST"])
@login_required
def report_found() -> str | Response:
    """Formulir dan penyimpanan laporan barang temuan."""
    return _handle_report("found")


def _parse_page_number(raw_page: str | None) -> int:
    """Memastikan nomor halaman selalu bilangan bulat positif (>= 1)."""
    try:
        page = int(raw_page or "1")
    except ValueError:
        return 1
    return max(1, page)


@bp.get("/items")
def list_items() -> str:
    """Menampilkan daftar barang publik dengan pencarian, filter, dan pagination.

    Query memakai parameterized SQL (?) agar aman dari SQL injection serta
    LIMIT/OFFSET agar halaman tetap ringan meski terdapat 1000+ laporan.
    """
    q = request.args.get("q", "").strip()[:100]
    report_type = request.args.get("type", "").strip()
    category = request.args.get("category", "").strip()
    location_zone = request.args.get("location_zone", "").strip()
    page = _parse_page_number(request.args.get("page"))

    if report_type not in ("lost", "found"):
        report_type = ""
    if category not in ITEM_CATEGORIES:
        category = ""
    if location_zone not in CAMPUS_ZONES:
        location_zone = ""

    clauses: list[str] = []
    params: list[Any] = []

    if q:
        like_term = f"%{q}%"
        clauses.append(
            "(items.title LIKE ? OR items.description_public LIKE ? "
            "OR COALESCE(items.brand, '') LIKE ? OR items.color LIKE ?)"
        )
        params.extend([like_term, like_term, like_term, like_term])

    if report_type:
        clauses.append("items.report_type = ?")
        params.append(report_type)

    if category:
        clauses.append("items.category = ?")
        params.append(category)

    if location_zone:
        clauses.append("items.location_zone = ?")
        params.append(location_zone)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    conn = get_db()

    total_row = conn.execute(
        f"SELECT COUNT(*) AS total FROM items {where_sql}",
        params,
    ).fetchone()
    total_items = int(total_row["total"]) if total_row is not None else 0
    total_pages = max(1, math.ceil(total_items / ITEMS_PER_PAGE))
    if page > total_pages:
        page = total_pages

    offset = (page - 1) * ITEMS_PER_PAGE

    # Hanya kolom publik yang diambil untuk daftar agar data privat tidak
    # pernah terbawa ke lapisan tampilan daftar barang.
    rows = conn.execute(
        f"""
        SELECT
            items.id,
            items.report_type,
            items.title,
            items.category,
            items.color,
            items.brand,
            items.description_public,
            items.location_zone,
            items.event_at,
            items.status,
            items.created_at,
            users.name AS reporter_name
        FROM items
        JOIN users ON users.id = items.reporter_id
        {where_sql}
        ORDER BY items.created_at DESC, items.id DESC
        LIMIT ? OFFSET ?
        """,
        [*params, ITEMS_PER_PAGE, offset],
    ).fetchall()

    filters = {
        "q": q,
        "type": report_type,
        "category": category,
        "location_zone": location_zone,
    }
    has_active_filters = any(filters.values())

    return render_template(
        "items/list.html",
        items=rows,
        filters=filters,
        has_active_filters=has_active_filters,
        categories=ITEM_CATEGORIES,
        campus_zones=CAMPUS_ZONES,
        status_labels=STATUS_LABELS,
        report_type_labels=REPORT_TYPE_LABELS,
        page=page,
        total_pages=total_pages,
        total_items=total_items,
    )


@bp.get("/items/<int:item_id>")
def detail(item_id: int) -> str:
    """Menampilkan detail barang dengan isolasi data privat di sisi backend.

    Keamanan berlapis (defense-in-depth): private_clue dan location_detail_private
    hanya dimasukkan ke context template apabila pengguna sedang login dan
    merupakan pelapor asli item tersebut. Pengguna lain tidak pernah menerimanya.
    """
    conn = get_db()
    row = conn.execute(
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
            items.created_at,
            users.name AS reporter_name
        FROM items
        JOIN users ON users.id = items.reporter_id
        WHERE items.id = ?
        """,
        (item_id,),
    ).fetchone()

    if row is None:
        abort(404)

    is_reporter = bool(
        current_user.is_authenticated and int(current_user.id) == int(row["reporter_id"])
    )

    public_item = {
        "id": int(row["id"]),
        "report_type": str(row["report_type"]),
        "title": str(row["title"]),
        "category": str(row["category"]),
        "color": str(row["color"]),
        "brand": row["brand"],
        "description_public": str(row["description_public"]),
        "location_zone": str(row["location_zone"]),
        "event_at": str(row["event_at"]),
        "status": str(row["status"]),
        "created_at": str(row["created_at"]),
        "reporter_name": str(row["reporter_name"]),
    }

    private_info: dict[str, str | None] | None = None
    if is_reporter:
        private_info = {
            "private_clue": row["private_clue"],
            "location_detail_private": row["location_detail_private"],
        }

    return render_template(
        "items/detail.html",
        item=public_item,
        is_reporter=is_reporter,
        private_info=private_info,
        status_labels=STATUS_LABELS,
        report_type_labels=REPORT_TYPE_LABELS,
    )
