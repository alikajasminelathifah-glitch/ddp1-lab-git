"""Blueprint halaman statistik agregat, terpisah dari logika query."""

from flask import Blueprint, render_template

from temubalik.db import get_db
from temubalik.services.stats import get_campus_stats

bp = Blueprint("stats", __name__)


@bp.get("/stats")
def index() -> str:
    """Tampilkan ringkasan kampus tanpa identitas atau detail lokasi pribadi."""
    return render_template("stats.html", stats=get_campus_stats(get_db()))
