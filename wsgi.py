"""Entry point WSGI untuk deployment ke PythonAnywhere."""

from __future__ import annotations

from temubalik import create_app

application = create_app()

if __name__ == "__main__":
    # debug=False secara default demi keamanan; jalankan lokal lewat `flask --app wsgi:application run`.
    application.run(debug=False)
