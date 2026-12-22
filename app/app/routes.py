from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_from_directory, session, abort
from psycopg.rows import dict_row
from psycopg import errors as pg_errors

from .db import connection
from .security import hash_password, verify_password, validate_password, login_required, new_csrf_token
from .uploads import save_image, delete_image

api = Blueprint("api", __name__)


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="Oczekiwano obiektu JSON.")
    return data


def current_user():
    with connection() as conn:
        return conn.execute(
            "SELECT id, username, email, role FROM users WHERE id = %s AND is_active = TRUE",
            (session["user_id"],)
        ).fetchone()


@api.get("/health")
def health():
    with connection() as conn:
        conn.execute("SELECT 1")
    return jsonify(status="ok")


@api.get("/auth/csrf")
def csrf_token():
    return jsonify(csrf_token=new_csrf_token())


@api.post("/auth/register")
def register():
    data = json_body()
    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not isinstance(username, str) or not 3 <= len(username) <= 50:
        abort(400, description="Nazwa użytkownika musi mieć od 3 do 50 znaków.")
    if not isinstance(email, str) or not 3 <= len(email) <= 255 or "@" not in email:
        abort(400, description="Podaj poprawny adres e-mail.")
    if not isinstance(password, str):
        abort(400, description="Nieprawidłowe hasło.")

    password_hash = hash_password(password)
    try:
        with connection() as conn:
            row = conn.execute(
                """INSERT INTO users (username, email, password_hash)
                   VALUES (%s, %s, %s)
                   RETURNING id, username, email""",
                (username, email, password_hash)
            ).fetchone()
        return jsonify(user=row), 201
    except pg_errors.UniqueViolation:
        return jsonify(error="Nazwa użytkownika lub e-mail są już zajęte."), 409


@api.post("/auth/login")
def login():
    data = json_body()
    username = data.get("username", "")
    password = data.get("password", "")
    if not isinstance(username, str) or not isinstance(password, str):
        abort(400, description="Nieprawidłowe dane logowania.")

    with connection() as conn:
        user = conn.execute(
            """SELECT id, username, email, password_hash, role
               FROM users WHERE username = %s AND is_active = TRUE""",
            (username,)
        ).fetchone()

    if not user or not verify_password(user["password_hash"], password):
        return jsonify(error="Nieprawidłowa nazwa użytkownika lub hasło."), 401

    # Rotacja identyfikatora sesji po uwierzytelnieniu.
    session.clear()
    session_id_regenerate = getattr(current_app.session_interface, "regenerate", None)
    if session_id_regenerate:
        session_id_regenerate(session)
    session["user_id"] = user["id"]
    session["csrf_token"] = __import__("secrets").token_urlsafe(32)

    return jsonify(
        user={"id": user["id"], "username": user["username"],
              "email": user["email"], "role": user["role"]},
        csrf_token=session["csrf_token"]
    )


@api.post("/auth/logout")
@login_required
def logout():
    session.clear()
    return jsonify(message="Wylogowano.")


@api.get("/users/me")
@login_required
def get_me():
    user = current_user()
    if not user:
        session.clear()
        return jsonify(error="Konto nie istnieje lub jest nieaktywne."), 401
    return jsonify(user=user)


@api.put("/users/me/username")
@login_required
def change_username():
    data = json_body()
    username = data.get("username", "")
    password = data.get("current_password", "")
    if not isinstance(username, str) or not 3 <= len(username.strip()) <= 50:
        abort(400, description="Nazwa musi mieć od 3 do 50 znaków.")
    with connection() as conn:
        user = conn.execute(
            "SELECT password_hash FROM users WHERE id = %s",
            (session["user_id"],)
        ).fetchone()
        if not user or not verify_password(user["password_hash"], password):
            return jsonify(error="Nieprawidłowe obecne hasło."), 403
        try:
            updated = conn.execute(
                "UPDATE users SET username = %s, updated_at = NOW() WHERE id = %s RETURNING id, username, email",
                (username.strip(), session["user_id"])
            ).fetchone()
        except pg_errors.UniqueViolation:
            return jsonify(error="Ta nazwa użytkownika jest już zajęta."), 409
    return jsonify(user=updated)


@api.put("/users/me/password")
@login_required
def change_password():
    data = json_body()
    old_password = data.get("current_password", "")
    new_password = data.get("new_password", "")
    with connection() as conn:
        user = conn.execute(
            "SELECT password_hash FROM users WHERE id = %s",
            (session["user_id"],)
        ).fetchone()
        if not user or not verify_password(user["password_hash"], old_password):
            return jsonify(error="Nieprawidłowe obecne hasło."), 403
        new_hash = hash_password(new_password)
        conn.execute(
            "UPDATE users SET password_hash = %s, updated_at = NOW() WHERE id = %s",
            (new_hash, session["user_id"])
        )
    # Unieważnij bieżącą sesję; użytkownik loguje się ponownie.
    session.clear()
    return jsonify(message="Hasło zmienione. Zaloguj się ponownie.")


@api.get("/posts")
def list_posts():
    with connection() as conn:
        rows = conn.execute(
            """SELECT p.id, p.title, p.content, p.created_at, p.updated_at,
                      p.user_id, u.username, p.category_id,
                      a.s3_key AS image_key
               FROM posts p
               LEFT JOIN users u ON u.id = p.user_id
               LEFT JOIN attachments a ON a.post_id = p.id
               WHERE p.status = 'published'
               ORDER BY p.created_at DESC"""
        ).fetchall()
    return jsonify(posts=rows)


@api.get("/posts/<int:post_id>")
def get_post(post_id):
    with connection() as conn:
        post = conn.execute(
            """SELECT p.id, p.title, p.content, p.created_at, p.updated_at,
                      p.user_id, u.username, p.category_id, a.s3_key AS image_key
               FROM posts p LEFT JOIN users u ON u.id = p.user_id
               LEFT JOIN attachments a ON a.post_id = p.id
               WHERE p.id = %s AND p.status = 'published'""",
            (post_id,)
        ).fetchone()
    if not post:
        abort(404, description="Nie znaleziono postu.")
    return jsonify(post=post)


@api.post("/posts")
@login_required
def create_post():
    title = request.form.get("title", "").strip()
    content = request.form.get("content", "").strip()
    if not title or len(title) > 200 or not content:
        abort(400, description="Tytuł (do 200 znaków) i treść są wymagane.")

    image_file = request.files.get("image")
    saved = save_image(image_file) if image_file and image_file.filename else None

    try:
        with connection() as conn:
            post = conn.execute(
                """INSERT INTO posts (user_id, title, content, status)
                   VALUES (%s, %s, %s, 'published')
                   RETURNING id, user_id, title, content, created_at""",
                (session["user_id"], title, content)
            ).fetchone()
            if saved:
                filename, mime, size = saved
                conn.execute(
                    """INSERT INTO attachments
                       (post_id, file_name, s3_key, mime_type, file_size)
                       VALUES (%s, %s, %s, %s, %s)""",
                    (post["id"], filename, filename, mime, size)
                )
        return jsonify(post=post, image_key=saved[0] if saved else None), 201
    except Exception:
        if saved:
            delete_image(saved[0])
        raise


@api.put("/posts/<int:post_id>")
@login_required
def update_post(post_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400, description="Oczekiwano JSON. Do zmiany obrazu użyj endpointu /image.")
    title = data.get("title")
    content = data.get("content")
    if title is None and content is None:
        abort(400, description="Brak pól do aktualizacji.")
    if title is not None and (not isinstance(title, str) or not title.strip() or len(title) > 200):
        abort(400, description="Nieprawidłowy tytuł.")
    if content is not None and (not isinstance(content, str) or not content.strip()):
        abort(400, description="Nieprawidłowa treść.")

    with connection() as conn:
        post = conn.execute("SELECT user_id FROM posts WHERE id = %s", (post_id,)).fetchone()
        if not post:
            abort(404, description="Nie znaleziono postu.")
        if post["user_id"] != session["user_id"]:
            abort(403, description="Możesz edytować tylko własne posty.")
        updated = conn.execute(
            """UPDATE posts SET title = COALESCE(%s, title),
                      content = COALESCE(%s, content), updated_at = NOW()
               WHERE id = %s RETURNING id, title, content, updated_at""",
            (title.strip() if title is not None else None,
             content.strip() if content is not None else None, post_id)
        ).fetchone()
    return jsonify(post=updated)


@api.post("/posts/<int:post_id>/image")
@login_required
def replace_post_image(post_id):
    with connection() as conn:
        post = conn.execute("SELECT user_id FROM posts WHERE id = %s", (post_id,)).fetchone()
        if not post:
            abort(404, description="Nie znaleziono postu.")
        if post["user_id"] != session["user_id"]:
            abort(403, description="Możesz zmieniać tylko własne posty.")
    saved = save_image(request.files.get("image"))
    old_filename = None
    try:
        with connection() as conn:
            old = conn.execute(
                "SELECT id, s3_key FROM attachments WHERE post_id = %s",
                (post_id,)
            ).fetchone()
            if old:
                old_filename = old["s3_key"]
                conn.execute("DELETE FROM attachments WHERE id = %s", (old["id"],))
            conn.execute(
                """INSERT INTO attachments
                   (post_id, file_name, s3_key, mime_type, file_size)
                   VALUES (%s, %s, %s, %s, %s)""",
                (post_id, saved[0], saved[0], saved[1], saved[2])
            )
        if old_filename:
            delete_image(old_filename)
    except Exception:
        delete_image(saved[0])
        raise
    return jsonify(image_key=saved[0])


@api.delete("/posts/<int:post_id>")
@login_required
def delete_post(post_id):
    with connection() as conn:
        post = conn.execute("SELECT user_id FROM posts WHERE id = %s", (post_id,)).fetchone()
        if not post:
            abort(404, description="Nie znaleziono postu.")
        if post["user_id"] != session["user_id"]:
            abort(403, description="Możesz usuwać tylko własne posty.")
        files = conn.execute("SELECT s3_key FROM attachments WHERE post_id = %s", (post_id,)).fetchall()
        conn.execute("DELETE FROM posts WHERE id = %s", (post_id,))
    for item in files:
        delete_image(item["s3_key"])
    return jsonify(message="Post usunięty.")


@api.get("/posts/<int:post_id>/comments")
def list_comments(post_id):
    with connection() as conn:
        exists = conn.execute("SELECT id FROM posts WHERE id = %s", (post_id,)).fetchone()
        if not exists:
            abort(404, description="Nie znaleziono postu.")
        rows = conn.execute(
            """SELECT c.id, c.post_id, c.user_id, c.parent_comment_id,
                      c.content, c.created_at, c.updated_at, u.username
               FROM comments c LEFT JOIN users u ON u.id = c.user_id
               WHERE c.post_id = %s ORDER BY c.created_at ASC""",
            (post_id,)
        ).fetchall()
    return jsonify(comments=rows)


@api.post("/posts/<int:post_id>/comments")
@login_required
def create_comment(post_id):
    data = json_body()
    content = data.get("content", "")
    parent_id = data.get("parent_comment_id")
    if not isinstance(content, str) or not content.strip():
        abort(400, description="Treść komentarza jest wymagana.")
    with connection() as conn:
        post = conn.execute("SELECT id FROM posts WHERE id = %s", (post_id,)).fetchone()
        if not post:
            abort(404, description="Nie znaleziono postu.")
        if parent_id is not None:
            parent = conn.execute(
                "SELECT id FROM comments WHERE id = %s AND post_id = %s",
                (parent_id, post_id)
            ).fetchone()
            if not parent:
                abort(400, description="Komentarz nadrzędny nie należy do tego postu.")
        comment = conn.execute(
            """INSERT INTO comments (post_id, user_id, parent_comment_id, content)
               VALUES (%s, %s, %s, %s)
               RETURNING id, post_id, user_id, parent_comment_id, content, created_at""",
            (post_id, session["user_id"], parent_id, content.strip())
        ).fetchone()
    return jsonify(comment=comment), 201


@api.put("/comments/<int:comment_id>")
@login_required
def update_comment(comment_id):
    data = json_body()
    content = data.get("content", "")
    if not isinstance(content, str) or not content.strip():
        abort(400, description="Treść komentarza jest wymagana.")
    with connection() as conn:
        comment = conn.execute("SELECT user_id FROM comments WHERE id = %s", (comment_id,)).fetchone()
        if not comment:
            abort(404, description="Nie znaleziono komentarza.")
        if comment["user_id"] != session["user_id"]:
            abort(403, description="Możesz edytować tylko własne komentarze.")
        updated = conn.execute(
            """UPDATE comments SET content = %s, updated_at = NOW()
               WHERE id = %s RETURNING id, post_id, content, updated_at""",
            (content.strip(), comment_id)
        ).fetchone()
    return jsonify(comment=updated)


@api.delete("/comments/<int:comment_id>")
@login_required
def delete_comment(comment_id):
    with connection() as conn:
        comment = conn.execute("SELECT user_id FROM comments WHERE id = %s", (comment_id,)).fetchone()
        if not comment:
            abort(404, description="Nie znaleziono komentarza.")
        if comment["user_id"] != session["user_id"]:
            abort(403, description="Możesz usuwać tylko własne komentarze.")
        conn.execute("DELETE FROM comments WHERE id = %s", (comment_id,))
    return jsonify(message="Komentarz usunięty.")


@api.get("/uploads/<path:filename>")
def get_upload(filename):
    # Nazwy plików są losowe; send_from_directory zabezpiecza przed traversal.
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename,
                               as_attachment=False, conditional=True)
