
import os
import psycopg
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv("DATABASE")


def get_connection():
    """
    Tworzy połączenie z PostgreSQL.
    Korzysta z konta o ograniczonych uprawnieniach.
    """

    if not DATABASE_URL:
        raise RuntimeError(
            "Nie znaleziono zmiennej DATABASE_URL w pliku .env"
        )

    try:
        connection = psycopg.connect(DATABASE_URL)
        return connection

    except psycopg.Error as error:
        print(f"Błąd połączenia z PostgreSQL: {error}")
        raise


def test_connection():
    """Sprawdza poprawność połączenia z bazą."""

    try:
        with get_connection() as connection:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT current_database(), current_user;
                """)

                database, user = cursor.fetchone()

                print("Połączenie z bazą działa poprawnie.")
                print(f"Baza danych: {database}")
                print(f"Użytkownik: {user}")

    except Exception as error:
        print(f"Nie udało się połączyć z bazą: {error}")


if __name__ == "__main__":
    test_connection()
