from contextlib import contextmanager
from psycopg.rows import dict_row
from connect_db import get_connection


@contextmanager
def connection():
    # Wymuszamy słownikowy format wierszy, aby kod mógł odwoływać się
    # do kolumn przez nazwy, np. row["id"]. Działa z istniejącym
    # get_connection() opartym na psycopg 3.
    with get_connection() as conn:
        conn.row_factory = dict_row
        yield conn
