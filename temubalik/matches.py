"""Blueprint halaman kecocokan otomatis (penghubung web untuk services/matcher.py)."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, render_template
from flask_login import current_user, login_required

from temubalik.db import get_db
from temubalik.items import REPORT_TYPE_LABELS, STATUS_LABELS
from temubalik.services.bridge import (
    CLAIM_STATUS_LABELS,
    INACTIVE_ITEM_STATUSES,
    build_match_reasons,
    classify_similarity,
    ensure_service_schema,
    item_row_to_matcher_dict,
)
from temubalik.services.matcher import cari_kecocokan

bp = Blueprint("matches", __name__)


@bp.get("/matches")
@login_required
def list_matches() -> str:
    """Menampilkan kandidat kecocokan untuk seluruh laporan aktif milik pengguna."""
    conn = get_db()
    ensure_service_schema(conn)

    placeholders = ",".join("?" for _ in INACTIVE_ITEM_STATUSES)
    rows = conn.execute(
        f"""
        SELECT
            items.id,
            items.reporter_id,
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
        WHERE items.status NOT IN ({placeholders})
        ORDER BY items.created_at DESC, items.id DESC
        """,
        tuple(INACTIVE_ITEM_STATUSES),
    ).fetchall()

    rows_by_id = {int(row["id"]): row for row in rows}
    matcher_dicts = {int(row["id"]): item_row_to_matcher_dict(row) for row in rows}
    all_candidates = list(matcher_dicts.values())

    # Ambil klaim aktif milik user agar tombol otomatis berubah ke "Lihat klaim"
    my_claims_rows = conn.execute(
        """
        SELECT id, found_report_id, status
        FROM service_claims
        WHERE claimant_id = ?
        ORDER BY id DESC
        """,
        (current_user.id,),
    ).fetchall()
    my_claim_by_found: dict[int, dict[str, Any]] = {}
    for crow in my_claims_rows:
        fid = int(crow["found_report_id"])
        if fid not in my_claim_by_found:
            my_claim_by_found[fid] = {
                "id": int(crow["id"]),
                "status": str(crow["status"]),
                "status_label": CLAIM_STATUS_LABELS.get(
                    str(crow["status"]), str(crow["status"])
                ),
            }

    # Hitung klaim masuk per barang temuan milik user
    incoming_rows = conn.execute(
        """
        SELECT found_report_id, COUNT(*) AS total
        FROM service_claims
        WHERE finder_id = ? AND status IN ('PENDING', 'APPROVED')
        GROUP BY found_report_id
        """,
        (current_user.id,),
    ).fetchall()
    incoming_count_by_found = {
        int(r["found_report_id"]): int(r["total"]) for r in incoming_rows
    }

    my_items = [row for row in rows if int(row["reporter_id"]) == int(current_user.id)]
    match_groups: list[dict[str, Any]] = []
    total_matches = 0

    for my_row in my_items:
        my_id = int(my_row["id"])
        source_dict = matcher_dicts[my_id]
        raw_matches = cari_kecocokan(source_dict, all_candidates, min_score=40)

        enriched_candidates: list[dict[str, Any]] = []
        for hit in raw_matches:
            cand_id = int(hit["report_id"])
            cand_row = rows_by_id.get(cand_id)
            if cand_row is None:
                continue

            score = float(hit["score"])
            tier_label, tier_class = classify_similarity(score)
            reasons = build_match_reasons(source_dict, matcher_dicts[cand_id])

            existing_claim = (
                my_claim_by_found.get(cand_id)
                if str(cand_row["report_type"]) == "found"
                else None
            )

            enriched_candidates.append(
                {
                    "item": cand_row,
                    "score": score,
                    "tier_label": tier_label,
                    "tier_class": tier_class,
                    "reasons": reasons,
                    "existing_claim": existing_claim,
                }
            )

        total_matches += len(enriched_candidates)
        match_groups.append(
            {
                "my_item": my_row,
                "candidates": enriched_candidates,
                "incoming_claims_count": incoming_count_by_found.get(my_id, 0),
            }
        )

    return render_template(
        "matches/list.html",
        match_groups=match_groups,
        total_matches=total_matches,
        has_my_items=bool(my_items),
        status_labels=STATUS_LABELS,
        report_type_labels=REPORT_TYPE_LABELS,
    )
