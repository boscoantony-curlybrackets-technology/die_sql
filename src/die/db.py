from __future__ import annotations
from contextlib import contextmanager
import psycopg

@contextmanager
def connect(dsn: str):
    conn = psycopg.connect(dsn)
    try:
        yield conn
    finally:
        conn.close()

def exec_sql(conn: psycopg.Connection, sql: str) -> None:
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
