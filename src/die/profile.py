# src/die/profile.py
from __future__ import annotations

from typing import Any, Optional
import json
import contextlib

# NOTE:
# psycopg3 rejects %I/%L-style placeholders because it interprets them as DB-API
# placeholders. Use pg_stat_user_tables for lightweight rowcount estimates instead.
ROWCOUNT_SQL = """
SELECT
  relname AS table_name,
  COALESCE(n_live_tup, 0)::bigint AS rowcount
FROM pg_stat_user_tables
WHERE schemaname = %s
ORDER BY relname;
"""

COLUMNS_SQL = """
SELECT
  c.table_name,
  c.column_name,
  c.data_type
FROM information_schema.columns c
JOIN information_schema.tables t
  ON t.table_schema = c.table_schema AND t.table_name = c.table_name
WHERE c.table_schema = %s
  AND t.table_type = 'BASE TABLE'
ORDER BY c.table_name, c.ordinal_position;
"""


def profile(conn, schema: str) -> dict[str, Any]:
    """
    Core profiling: expects a DB-API connection with .cursor().
    Returns:
      - rowcounts: estimated from pg_stat_user_tables (fast, no full scans)
      - columns: information_schema columns
    """
    with conn.cursor() as cur:
        cur.execute(ROWCOUNT_SQL, (schema,))
        rowcounts = {r[0]: int(r[1]) for r in cur.fetchall()}

        cur.execute(COLUMNS_SQL, (schema,))
        cols = cur.fetchall()

    tables: dict[str, dict[str, Any]] = {}
    for table_name, col_name, data_type in cols:
        t = tables.setdefault(
            table_name,
            {"rowcount": rowcounts.get(table_name, 0), "columns": []},
        )
        t["columns"].append({"name": col_name, "data_type": data_type})

    return {"schema": schema, "tables": tables}


def _connect_direct_cm(dsn: str):
    try:
        import psycopg  # type: ignore

        @contextlib.contextmanager
        def _cm():
            conn = psycopg.connect(dsn)
            try:
                yield conn
            finally:
                conn.close()

        return _cm()
    except Exception:
        pass

    try:
        import psycopg2  # type: ignore

        @contextlib.contextmanager
        def _cm():
            conn = psycopg2.connect(dsn)
            try:
                yield conn
            finally:
                conn.close()

        return _cm()
    except Exception as e:
        raise RuntimeError(
            "Could not open a PostgreSQL connection. "
            "Ensure die.db has connect() returning a connection/context manager, "
            "or install psycopg/psycopg2."
        ) from e


def _connect_cm(dsn: str):
    """
    Prefer die.db helpers. Normalize to a context manager that yields a connection.
    Handles cases where die.db.connect returns either a connection or a context manager.
    """
    try:
        from die import db as die_db  # type: ignore

        for name in ("connect", "open", "get_conn", "get_connection"):
            fn = getattr(die_db, name, None)
            if not callable(fn):
                continue

            obj = fn(dsn)

            # already a context manager
            if hasattr(obj, "__enter__") and hasattr(obj, "__exit__"):
                return obj

            # raw connection object
            @contextlib.contextmanager
            def _cm():
                conn = obj
                try:
                    yield conn
                finally:
                    try:
                        conn.close()
                    except Exception:
                        pass

            return _cm()
    except Exception:
        pass

    return _connect_direct_cm(dsn)


def profile_schema(dsn: str, schema: str = "public", out_path: Optional[str] = None) -> dict[str, Any]:
    """
    Public wrapper used by CLI: takes DSN string, opens a connection via context manager,
    calls profile(conn, schema), then closes.
    """
    with _connect_cm(dsn) as conn:
        obj = profile(conn, schema)
        if out_path:
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(obj, f, indent=2, default=str)
        return obj
