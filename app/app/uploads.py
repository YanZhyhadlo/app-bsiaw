import os
import secrets
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from flask import current_app, abort
from werkzeug.utils import secure_filename

ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
ALLOWED_MIMES = {"image/jpeg", "image/png", "image/webp"}


def save_image(file_storage) -> tuple[str, str, int]:
    if not file_storage or not file_storage.filename:
        abort(400, description="Nie wybrano obrazu.")

    original = secure_filename(file_storage.filename)
    if not original:
        abort(400, description="Nieprawidłowa nazwa pliku.")

    raw = file_storage.read()
    max_bytes = current_app.config["MAX_CONTENT_LENGTH"]
    if not raw or len(raw) > max_bytes:
        abort(413, description="Plik jest pusty lub przekracza limit rozmiaru.")

    try:
        from io import BytesIO
        image = Image.open(BytesIO(raw))
        image.verify()
        fmt = image.format
    except (UnidentifiedImageError, OSError, ValueError):
        abort(400, description="Przesłany plik nie jest poprawnym obrazem.")

    if fmt not in ALLOWED_FORMATS:
        abort(400, description="Dozwolone formaty: JPEG, PNG, WEBP.")

    # Ponowne otwarcie i pełne dekodowanie obrazu.
    try:
        image = Image.open(__import__("io").BytesIO(raw))
        image.load()
    except Exception:
        abort(400, description="Nie można odczytać obrazu.")

    filename = secrets.token_hex(24) + ALLOWED_FORMATS[fmt]
    upload_dir = Path(current_app.config["UPLOAD_FOLDER"])
    upload_dir.mkdir(parents=True, exist_ok=True)
    target = upload_dir / filename
    target.write_bytes(raw)

    # MIME ustalany na podstawie zweryfikowanego formatu, nie od klienta.
    mime = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}[fmt]
    return filename, mime, len(raw)


def delete_image(filename: str | None) -> None:
    if not filename:
        return
    path = (Path(current_app.config["UPLOAD_FOLDER"]) / filename).resolve()
    root = Path(current_app.config["UPLOAD_FOLDER"]).resolve()
    if root in path.parents and path.is_file():
        path.unlink(missing_ok=True)
