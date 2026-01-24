from __future__ import annotations
import asyncpg
from fastapi import FastAPI, Query, HTTPException
from typing import Any, Optional

_ALLOWED_SCHEMAS = {"norm", "bi"}

def create_app(dsn: str) -> FastAPI:
    app = FastAPI(title="DIE – Decision Intelligence Engine API", version="0.1.0")

    @app.on_event("startup")
    async def startup():
        app.state.pool = await asyncpg.create_pool(dsn=dsn, min_size=1, max_size=10)

    @app.on_event("shutdown")
    async def shutdown():
        await app.state.pool.close()

    @app.get("/health")
    async def health():
        async with app.state.pool.acquire() as con:
            v = await con.fetchval("SELECT 1;")
        return {"ok": True, "db": v}

    @app.get("/meta/tables")
    async def meta_tables():
        sql = """
        SELECT table_schema, table_name, table_type
        FROM information_schema.tables
        WHERE table_schema IN ('norm','bi')
        UNION ALL
        SELECT table_schema, table_name, 'VIEW' AS table_type
        FROM information_schema.views
        WHERE table_schema IN ('norm','bi')
        ORDER BY table_schema, table_name;
        """
        async with app.state.pool.acquire() as con:
            rows = await con.fetch(sql)
        return [{"schema": r["table_schema"], "name": r["table_name"], "type": r["table_type"]} for r in rows]

    def _safe_name(name: str) -> str:
        if not name or not name.replace("_", "").isalnum():
            raise HTTPException(status_code=400, detail="Unsafe name")
        return name

    async def _fetch_paginated(
        con,
        schema: str,
        name: str,
        limit: int,
        offset: int,
        from_dt: Optional[str],
        to_dt: Optional[str],
    ):
        if schema not in _ALLOWED_SCHEMAS:
            raise HTTPException(status_code=400, detail="Schema not allowed")

        _safe_name(name)

        cols = await con.fetch(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema=$1 AND table_name=$2
            """,
            schema,
            name,
        )
        colset = {c["column_name"] for c in cols}
        time_cols = ["activity_timestamp", "order_timestamp", "opened_at"]
        chosen = next((c for c in time_cols if c in colset), None)

        where = ""
        params: list[Any] = []
        if chosen and (from_dt or to_dt):
            parts = []
            if from_dt:
                params.append(from_dt)
                parts.append(f"{chosen} >= ${len(params)}::timestamptz")
            if to_dt:
                params.append(to_dt)
                parts.append(f"{chosen} <= ${len(params)}::timestamptz")
            where = "WHERE " + " AND ".join(parts)

        params.extend([limit, offset])
        sql = f"SELECT * FROM {schema}.{name} {where} LIMIT ${len(params)-1} OFFSET ${len(params)}"
        rows = await con.fetch(sql, *params)
        return [dict(r) for r in rows]

    @app.get("/dimensions/{name}")
    async def get_dimension(name: str, limit: int = Query(100, ge=1, le=5000), offset: int = Query(0, ge=0)):
        async with app.state.pool.acquire() as con:
            return await _fetch_paginated(con, "norm", name, limit, offset, None, None)

    @app.get("/facts/{name}")
    async def get_fact(
        name: str,
        limit: int = Query(100, ge=1, le=5000),
        offset: int = Query(0, ge=0),
        from_dt: Optional[str] = Query(None, alias="from"),
        to_dt: Optional[str] = Query(None, alias="to"),
    ):
        async with app.state.pool.acquire() as con:
            return await _fetch_paginated(con, "norm", name, limit, offset, from_dt, to_dt)

    @app.get("/views/{name}")
    async def get_view(
        name: str,
        limit: int = Query(100, ge=1, le=5000),
        offset: int = Query(0, ge=0),
        from_dt: Optional[str] = Query(None, alias="from"),
        to_dt: Optional[str] = Query(None, alias="to"),
    ):
        async with app.state.pool.acquire() as con:
            return await _fetch_paginated(con, "bi", name, limit, offset, from_dt, to_dt)

    @app.get("/views/{name}/schema")
    async def view_schema(name: str):
        _safe_name(name)
        async with app.state.pool.acquire() as con:
            rows = await con.fetch(
                """
                SELECT column_name, data_type
                FROM information_schema.columns
                WHERE table_schema='bi' AND table_name=$1
                ORDER BY ordinal_position
                """,
                name,
            )
        if not rows:
            raise HTTPException(status_code=404, detail="View not found")
        return [{"column": r["column_name"], "type": r["data_type"]} for r in rows]

    return app


def run_server(dsn: str, host: str = "127.0.0.1", port: int = 8000) -> None:
    """Run the FastAPI server.

    This function is the stable integration point for the CLI (and any external
    callers). The project expects `die.api.server` to expose a callable named
    `run_server(dsn, host, port)`.

    Args:
        dsn: PostgreSQL DSN, e.g. "postgresql://user@localhost:5432/db".
        host: Bind address.
        port: Bind port.
    """

    # Import here to keep the dependency optional for non-API use cases.
    import uvicorn

    app = create_app(dsn)
    uvicorn.run(app, host=host, port=port)
