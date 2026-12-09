"""Application factory untuk TemuBalik UI."""

from __future__ import annotations

from typing import Any

from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect

from config import Config
from temubalik import auth, claims, db, handoffs, items, main, matches, stats
from temubalik.timeutils import utc_str_to_wib_display

csrf = CSRFProtect()


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Membuat dan mengonfigurasi instance Flask (pola Application Factory)."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    if app.config.get("IS_PRODUCTION") and not app.config.get("TESTING"):
        if not app.config.get("SECRET_KEY"):
            raise RuntimeError(
                "SECRET_KEY wajib diatur di environment variable pada mode produksi."
            )

    # Ekstensi keamanan & sesi
    csrf.init_app(app)
    auth.login_manager.init_app(app)
    db.init_app(app)

    # Filter & helper Jinja agar template konsisten di semua milestone
    app.jinja_env.filters["wib"] = utc_str_to_wib_display

    @app.context_processor
    def inject_template_helpers() -> dict[str, Any]:
        def endpoint_exists(endpoint_name: str) -> bool:
            return endpoint_name in app.view_functions

        return {"endpoint_exists": endpoint_exists}

    # Blueprint aktif: M1 (main, auth), M2 (items), Integrasi M3-M5 (matches, claims, handoffs)
    app.register_blueprint(main.bp)
    app.register_blueprint(auth.bp)
    app.register_blueprint(items.bp)
    app.register_blueprint(matches.bp)
    app.register_blueprint(claims.bp)
    app.register_blueprint(handoffs.bp)
    app.register_blueprint(stats.bp)

    # Halaman error berbahasa Indonesia dengan jalan keluar jelas
    @app.errorhandler(403)
    def forbidden(_error: Exception) -> tuple[str, int]:
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_error: Exception) -> tuple[str, int]:
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error: Exception) -> tuple[str, int]:
        return render_template("errors/500.html"), 500

    return app
