import hmac
import secrets
from functools import wraps

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from flask import abort, jsonify, request, session

password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    validate_password(password)
    return password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, TypeError):
        return False


def validate_password(password: str) -> None:
    if not isinstance(password, str) or len(password) < 8:
        abort(400, description="Hasło musi mieć co najmniej 8 znaków.")
    # Celowo bez wymuszania znaków specjalnych. Blokada popularnych haseł.
    common = {
        "password", "password123", "qwerty123", "12345678",
        "123456789", "admin123", "letmein", "zaq12wsx"
    }
    if password.strip().lower() in common:
        abort(400, description="To hasło jest zbyt popularne.")


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not session.get("user_id"):
            return jsonify(error="Wymagane zalogowanie."), 401
        return fn(*args, **kwargs)
    return wrapper


def csrf_protect():
    # Ochrona dla wszystkich metod zmieniających stan.
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        expected = session.get("csrf_token")
        supplied = request.headers.get("X-CSRF-Token", "")
        if not expected or not supplied or not hmac.compare_digest(expected, supplied):
            abort(403, description="Nieprawidłowy lub brakujący token CSRF.")


def new_csrf_token() -> str:
    token = secrets.token_urlsafe(32)
    session["csrf_token"] = token
    return token
