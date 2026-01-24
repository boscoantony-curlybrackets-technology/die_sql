# src/die/introspect.py
from __future__ import annotations

from typing import Any, Optional
import json
import contextlib

INTROSPECT_SQL = """
SELECT
  table_schema AS schema,
  table_name   AS name,
  column_name  AS col,
  data_type,
  is_nullable,
  ordinal_position
FROM information_schema.columns
WHERE table_schema = %(schema)s
ORDER BY table_schema, table_name, ordinal_position;
"""


def introspect(conn, schema: str) -> dict[str, Any]:
    with conn.cursor() as cur:
        cur.execute(INTROSPECT_SQL, {"schema": schema})
        rows = cur.fetchall()

    tables = {}
    for r in rows:
        sch, tnm, col, dt, nullable, _ = r
        key = (sch, tnm)
        if key not in tables:
            tables[key] = {"schema": sch, "name": tnm, "columns": []}
        tables[key]["columns"].append(
            {"name": col, "data_type": dt, "nullable": (str(nullable).upper() == "YES")}
        )

    return {"schema": schema, "tables": list(tables.values())}


def _connect_direct_cm(dsn: str):
    try:
        import psycopg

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

    import psycopg2

    @contextlib.contextmanager
    def _cm():
        conn = psycopg2.connect(dsn)
        try:
            yield conn
        finally:
            conn.close()

    return _cm()


def _connect_cm(dsn: str):
    try:
        from die import db as die_db

        for name in ("connect", "open", "get_conn", "get_connection"):
            fn = getattr(die_db, name, None)
            if not callable(fn):
                continue

            obj = fn(dsn)

            if hasattr(obj, "__enter__"):
                return obj

            @contextlib.contextmanager
            def _cm():
                conn = obj
                try:
                    yield conn
                finally:
                    conn.close()

            return _cm()
    except Exception:
        pass

    return _connect_direct_cm(dsn)


def introspect_schema(dsn: str, schema: str = "public", out_path: Optional[str] = None):
    with _connect_cm(dsn) as conn:
        obj = introspect(conn, schema)
        if out_path:
            with open(out_path, "w", encoding="utf-8") as f:
                json.dump(obj, f, indent=2)
        return obj
