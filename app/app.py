import os
import secrets
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, jsonify, request
from flask import render_template
from flask_session import Session
from werkzeug.middleware.proxy_fix import ProxyFix

from app.routes import api
from app.security import csrf_protect

load_dotenv()
ROOT = Path(__file__).resolve().parent


def create_app():
    app = Flask(__name__)
    secret = os.getenv("SECRET_KEY")
    if not secret or len(secret) < 32:
        raise RuntimeError("Ustaw SECRET_KEY (minimum 32 znaki) w .env.")

    app.config.update(
        SECRET_KEY=secret,
        SESSION_TYPE="filesystem",
        SESSION_FILE_DIR=str(ROOT / "instance" / "sessions"),
        SESSION_PERMANENT=False,
        SESSION_USE_SIGNER=True,
        SESSION_COOKIE_NAME="forum_session",
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "1") == "1",
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=1800,
        MAX_CONTENT_LENGTH=int(os.getenv("MAX_UPLOAD_MB", "5")) * 1024 * 1024,
        UPLOAD_FOLDER=str(ROOT / "uploads"),
        JSON_SORT_KEYS=False,
    )
    Path(app.config["SESSION_FILE_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    # Używaj ProxyFix tylko gdy aplikacja stoi za zaufanym reverse proxy.
    if os.getenv("TRUST_PROXY", "0") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    Session(app)
    app.register_blueprint(api)

    @app.before_request
    def csrf_check():
        # Endpoint wydający token i logowanie/rejestracja nie mają jeszcze sesji.
        if request.endpoint not in {"api.csrf_token", "api.login", "api.register", "health"}:
            csrf_protect()

    @app.after_request
    def security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
        if request.is_secure:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    @app.errorhandler(400)
    @app.errorhandler(401)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    @app.errorhandler(500)
    def handle_error(error):
        code = getattr(error, "code", 500)
        description = getattr(error, "description", "Wystąpił błąd serwera.")
        if code == 500:
            app.logger.exception("Nieobsłużony błąd aplikacji")
            description = "Wystąpił błąd serwera."
        return jsonify(error=description), code

    return app

app = create_app()

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/login")
def login_page():
    return render_template("login.html")

@app.get("/register")
def register_page():
    return render_template("register.html")

@app.get("/account")
def account_page():
    return render_template("account.html")

@app.get("/post/new")
def post_new_page():
    return render_template("post_new.html")

@app.get("/post/<int:post_id>")
def post_detail_page(post_id):
    return render_template("post_detail.html", post_id=post_id)

@app.get("/post/<int:post_id>/edit")
def post_edit_page(post_id):
    return render_template("post_edit.html", post_id=post_id)

if __name__ == "__main__":
    # Debug wyłączony. Serwer developerski nie jest serwerem produkcyjnym.
    app.run(host="0.0.0.0", port=5000, debug=False)
