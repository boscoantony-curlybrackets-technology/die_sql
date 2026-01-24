# src/die/sample.py
from __future__ import annotations

import os
from typing import Optional
import asyncpg


def _dsn(dsn: Optional[str]) -> str:
    return dsn or os.environ.get("DIE_DSN", "")


async def init_sample(dsn: Optional[str] = None, schema: str = "public") -> None:
    dsn = _dsn(dsn)
    sql = f"""
    CREATE TABLE IF NOT EXISTS {schema}.raw_user_activity (
      activity_id BIGSERIAL PRIMARY KEY,
      user_id INT NOT NULL,
      username TEXT NOT NULL,
      email TEXT NOT NULL,
      country TEXT NOT NULL,
      device_type TEXT NOT NULL,
      status_code TEXT NOT NULL,
      status_name TEXT NOT NULL,
      plan_code TEXT NOT NULL,
      plan_name TEXT NOT NULL,
      activity_type TEXT NOT NULL,
      score NUMERIC,
      session_duration_seconds INT,
      purchase_amount NUMERIC,
      activity_timestamp TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE TABLE IF NOT EXISTS {schema}.raw_orders (
      order_id BIGSERIAL PRIMARY KEY,
      user_id INT NOT NULL,
      username TEXT NOT NULL,
      email TEXT NOT NULL,
      country TEXT NOT NULL,
      product_code TEXT NOT NULL,
      product_name TEXT NOT NULL,
      category TEXT NOT NULL,
      price NUMERIC NOT NULL,
      quantity INT NOT NULL,
      order_status TEXT NOT NULL,
      order_timestamp TIMESTAMPTZ NOT NULL DEFAULT now()
    );

    CREATE TABLE IF NOT EXISTS {schema}.raw_support_tickets (
      ticket_id BIGSERIAL PRIMARY KEY,
      user_id INT NOT NULL,
      username TEXT NOT NULL,
      email TEXT NOT NULL,
      country TEXT NOT NULL,
      issue_type TEXT NOT NULL,
      priority TEXT NOT NULL,
      status TEXT NOT NULL,
      agent_name TEXT NOT NULL,
      opened_at TIMESTAMPTZ NOT NULL DEFAULT now(),
      closed_at TIMESTAMPTZ NULL
    );
    """

    conn = await asyncpg.connect(dsn=dsn)
    try:
        await conn.execute(sql)
    finally:
        await conn.close()


async def seed_sample(dsn: Optional[str] = None, schema: str = "public", rows: int = 20000) -> None:
    dsn = _dsn(dsn)

    sql = f"""
    INSERT INTO {schema}.raw_orders (
      user_id, username, email, country,
      product_code, product_name, category,
      price, quantity, order_status, order_timestamp
    )
    SELECT
      (1000 + (g % 5000))::int,
      'user_' || (1000 + (g % 5000))::text,
      'user_' || (1000 + (g % 5000))::text || '@example.com',
      (ARRAY['CA','US','IN','UK','AU'])[(1 + (random()*4)::int)],
      (ARRAY['P100','P200','P300','P400','P500'])[(1 + (random()*4)::int)],
      (ARRAY['Widget','Gadget','Module','Bundle','Add-on'])[(1 + (random()*4)::int)],
      (ARRAY['core','addons','services'])[(1 + (random()*2)::int)],
      round((random()*500)::numeric, 2),
      (1 + (random()*5)::int),
      (ARRAY['PENDING','PAID','REFUNDED','CANCELLED'])[(1 + (random()*3)::int)],
      now() - ((random()*90)::int * interval '1 day')
    FROM generate_series(1, {max(1, rows // 3)}) g;

    INSERT INTO {schema}.raw_support_tickets (
      user_id, username, email, country,
      issue_type, priority, status, agent_name, opened_at, closed_at
    )
    SELECT
      (1000 + (g % 5000))::int,
      'user_' || (1000 + (g % 5000))::text,
      'user_' || (1000 + (g % 5000))::text || '@example.com',
      (ARRAY['CA','US','IN','UK','AU'])[(1 + (random()*4)::int)],
      (ARRAY['billing','bug','howto','account','performance'])[(1 + (random()*4)::int)],
      (ARRAY['LOW','MEDIUM','HIGH','URGENT'])[(1 + (random()*3)::int)],
      (ARRAY['OPEN','IN_PROGRESS','WAITING','CLOSED'])[(1 + (random()*3)::int)],
      (ARRAY['Ava','Noah','Mia','Liam','Zoe'])[(1 + (random()*4)::int)],
      now() - ((random()*30)::int * interval '1 day'),
      CASE WHEN random() < 0.7 THEN now() - ((random()*10)::int * interval '1 day') ELSE NULL END
    FROM generate_series(1, {max(1, rows // 10)}) g;
    """

    conn = await asyncpg.connect(dsn=dsn)
    try:
        await conn.execute(sql)
    finally:
        await conn.close()
