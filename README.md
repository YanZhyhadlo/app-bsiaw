# Backend forum – Flask + PostgreSQL

## Założenia
- Python 3.10+
- Istniejący `config_bd.py` z funkcją `get_connection()`.
- Istniejący schemat PostgreSQL: `users`, `posts`, `comments`, `attachments`.
- Backend ustawia `dict_row` na zwróconym połączeniu, więc istniejące
  `get_connection()` oparte na psycopg 3 może pozostać bez zmian.

## Instalacja
Umieść `app.py`, katalog `app/`, `requirements.txt` i `.env` w katalogu obok
Twojego `config_bd.py`.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
```

Uzupełnij `DATABASE_URL` oraz wygeneruj sekret, np.:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```
Wstaw wynik do `SECRET_KEY`. Nie umieszczaj `.env` w Git.

Lokalny HTTP: ustaw `COOKIE_SECURE=0` wyłącznie do testów na localhost.
Na środowisku HTTPS ustaw `COOKIE_SECURE=1`.

Uruchom:
```bash
python app.py
```
Aplikacja nasłuchuje na `http://127.0.0.1:5000`.

## Istotna zgodność z bazą
Moduł `app/db.py` ustawia `conn.row_factory = dict_row` na połączeniu
zwróconym przez istniejące `get_connection()`. Nie trzeba zmieniać
`config_bd.py`, o ile zwraca ono połączenie psycopg 3.

Tabela `attachments` z wcześniejszego schematu ma kolumny:
`post_id`, `comment_id`, `file_name`, `s3_key`, `mime_type`, `file_size`.
W lokalnym wariancie `s3_key` przechowuje nazwę pliku. To nie jest połączenie z AWS S3.

## API
Wszystkie operacje modyfikujące dane wymagają nagłówka `X-CSRF-Token`.
Najpierw pobierz token przez `GET /auth/csrf`. Po zalogowaniu token jest zwracany
również w odpowiedzi logowania.

- `POST /auth/register` JSON: `username`, `email`, `password`
- `POST /auth/login` JSON: `username`, `password`
- `POST /auth/logout`
- `GET /users/me`
- `PUT /users/me/username` JSON: `username`, `current_password`
- `PUT /users/me/password` JSON: `current_password`, `new_password`
- `GET /posts`
- `GET /posts/<id>`
- `POST /posts` multipart/form-data: `title`, `content`, opcjonalnie `image`
- `PUT /posts/<id>` JSON: `title` i/lub `content`
- `POST /posts/<id>/image` multipart/form-data: `image`
- `DELETE /posts/<id>`
- `GET /posts/<id>/comments`
- `POST /posts/<id>/comments` JSON: `content`, opcjonalnie `parent_comment_id`
- `PUT /comments/<id>` JSON: `content`
- `DELETE /comments/<id>`
- `GET /uploads/<filename>`

## Uwaga dotycząca transakcji i produkcji
Pliki i baza danych nie tworzą jednej wspólnej transakcji. Kod usuwa nowy plik,
jeśli zapis do bazy się nie powiedzie; w przypadku awarii procesu w trakcie
operacji może być potrzebne okresowe sprzątanie osieroconych plików.

Sesje są przechowywane na dysku serwera (Flask-Session), nie w PostgreSQL.
Przy wielu instancjach aplikacji potrzebny będzie współdzielony magazyn sesji.

Przed wystawieniem aplikacji publicznie uruchom ją za reverse proxy z HTTPS,
ustaw `COOKIE_SECURE=1`, ogranicz dostęp sieciowy do katalogu uploads i skonfiguruj
serwer statyczny/reverse proxy. Nie używaj `app.run()` jako serwera produkcyjnego.
