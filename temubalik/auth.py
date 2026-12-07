"""Blueprint autentikasi: registrasi, login, logout, dan validasi redirect."""

from __future__ import annotations

import re
import sqlite3
from urllib.parse import urlparse

from flask import Blueprint, Response, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from werkzeug.security import check_password_hash, generate_password_hash

from temubalik.constants import (
    MAX_EMAIL_LEN,
    MAX_NAME_LEN,
    MAX_PASSWORD_LEN,
    MIN_PASSWORD_LEN,
)
from temubalik.db import get_db, transaction
from temubalik.timeutils import utc_now_str

bp = Blueprint("auth", __name__)
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message = "Masuk terlebih dahulu untuk mengakses halaman tersebut."
login_manager.login_message_category = "info"

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class User(UserMixin):
    """Representasi pengguna terautentikasi untuk sesi Flask-Login."""

    def __init__(self, user_id: int, name: str, email: str, role: str) -> None:
        self.id = user_id
        self.name = name
        self.email = email
        self.role = role

    @classmethod
    def from_row(cls, row: sqlite3.Row) -> User:
        """Membangun objek User dari baris hasil query SQLite."""
        return cls(
            user_id=int(row["id"]),
            name=str(row["name"]),
            email=str(row["email"]),
            role=str(row["role"]),
        )


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    """Memuat ulang pengguna dari database berdasarkan ID di sesi cookie."""
    try:
        numeric_id = int(user_id)
    except ValueError:
        return None

    conn = get_db()
    row = conn.execute(
        "SELECT id, name, email, role FROM users WHERE id = ?",
        (numeric_id,),
    ).fetchone()
    return User.from_row(row) if row is not None else None


def is_safe_redirect_url(target: str | None) -> bool:
    """Memastikan parameter 'next' hanya mengarah ke path internal aplikasi.

    Pemeriksaan ini mencegah celah Open Redirect: penyerang tidak bisa menipu
    pengguna dengan tautan seperti /login?next=https://situs-phishing.example
    atau //situs-phishing.example agar dialihkan keluar setelah login.
    """
    if not target:
        return False
    cleaned = target.strip()
    if "\\" in cleaned:
        return False
    parsed = urlparse(cleaned)
    return (
        parsed.scheme == ""
        and parsed.netloc == ""
        and cleaned.startswith("/")
        and not cleaned.startswith("//")
    )


def _validate_registration(
    name: str,
    email: str,
    password: str,
    password_confirm: str,
) -> dict[str, str]:
    """Memvalidasi input formulir registrasi dan mengembalikan peta error per field."""
    errors: dict[str, str] = {}

    if not name:
        errors["name"] = "Nama lengkap wajib diisi."
    elif len(name) > MAX_NAME_LEN:
        errors["name"] = f"Nama terlalu panjang (maksimal {MAX_NAME_LEN} karakter)."

    if not email:
        errors["email"] = "Alamat email wajib diisi."
    elif len(email) > MAX_EMAIL_LEN or not EMAIL_PATTERN.match(email):
        errors["email"] = "Format email tidak valid. Contoh: nama@contoh.com."

    if len(password) < MIN_PASSWORD_LEN:
        errors["password"] = (
            f"Kata sandi minimal {MIN_PASSWORD_LEN} karakter agar akun lebih aman."
        )
    elif len(password) > MAX_PASSWORD_LEN:
        errors["password"] = (
            f"Kata sandi terlalu panjang (maksimal {MAX_PASSWORD_LEN} karakter)."
        )

    if password != password_confirm:
        errors["password_confirm"] = (
            "Konfirmasi kata sandi tidak sama. Ketik ulang dengan teliti."
        )

    return errors


@bp.route("/register", methods=["GET", "POST"])
def register() -> str | Response:
    """Mendaftarkan akun mahasiswa baru dengan password ter-hash."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    form_data = {"name": "", "email": ""}
    errors: dict[str, str] = {}

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        password_confirm = request.form.get("password_confirm", "")
        form_data = {"name": name, "email": email}

        errors = _validate_registration(name, email, password, password_confirm)
        if not errors:
            # Password tidak pernah disimpan apa adanya. generate_password_hash
            # menambahkan salt acak dan hash satu arah agar kebocoran database
            # tidak langsung membuka kata sandi asli pengguna.
            password_hash = generate_password_hash(password)
            conn = get_db()
            try:
                with transaction(conn):
                    conn.execute(
                        """
                        INSERT INTO users (name, email, password_hash, role, created_at)
                        VALUES (?, ?, ?, 'student', ?)
                        """,
                        (name, email, password_hash, utc_now_str()),
                    )
            except sqlite3.IntegrityError:
                errors["email"] = (
                    "Email ini sudah terdaftar. Masuk dengan akun yang ada atau "
                    "gunakan email lain."
                )
            else:
                flash(
                    "Akun berhasil dibuat. Silakan masuk menggunakan email dan kata sandi kamu.",
                    "success",
                )
                return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form_data=form_data, errors=errors)


@bp.route("/login", methods=["GET", "POST"])
def login() -> str | Response:
    """Memverifikasi kredensial dan membuat sesi login."""
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    next_url = request.args.get("next") or request.form.get("next") or ""
    form_data = {"email": ""}
    errors: dict[str, str] = {}

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        form_data = {"email": email}

        if not email:
            errors["email"] = "Masukkan email yang kamu daftarkan."
        if not password:
            errors["password"] = "Masukkan kata sandi akunmu."

        if not errors:
            conn = get_db()
            row = conn.execute(
                "SELECT id, name, email, password_hash, role FROM users WHERE email = ?",
                (email,),
            ).fetchone()

            if row is None or not check_password_hash(str(row["password_hash"]), password):
                errors["general"] = (
                    "Email atau kata sandi tidak cocok. Periksa kembali penulisan "
                    "atau daftar jika belum memiliki akun."
                )
            else:
                user = User.from_row(row)
                login_user(user)
                flash(f"Selamat datang kembali, {user.name}.", "success")
                if is_safe_redirect_url(next_url):
                    return redirect(next_url)
                return redirect(url_for("main.dashboard"))

    safe_next = next_url if is_safe_redirect_url(next_url) else ""
    return render_template(
        "auth/login.html",
        form_data=form_data,
        errors=errors,
        next_url=safe_next,
    )


@bp.post("/logout")
@login_required
def logout() -> Response:
    """Mengakhiri sesi login pengguna lewat POST agar terlindungi CSRF."""
    logout_user()
    flash("Kamu sudah keluar dari akun.", "info")
    return redirect(url_for("main.index"))
