# src/die/generate.py
from __future__ import annotations

from pathlib import Path
from typing import Any, Iterable, Optional

# This module generates SQL migration files for the normalization output.
# It is designed to be defensive: if planner output is missing optional keys,
# we fall back to sane defaults (norm/bi).

def _ident(s: str) -> str:
    # very small ident sanitizer; assumes internal generator only
    return s.replace('"', '""')


def _pick_ts_column(columns: list[dict[str, Any]]) -> Optional[str]:
    """Pick a best-effort timestamp column from introspected columns.

    Datasets vary (e.g. raw_user_activity may not have observed_at). We prefer
    a column whose data_type contains "timestamp" (or "date" as a fallback),
    with a name heuristic to select a likely "event time".
    """

    if not columns:
        return None

    # collect candidates
    ts_like: list[tuple[int, str]] = []
    for c in columns:
        name = str(c.get("name", ""))
        dt = str(c.get("data_type", "")).lower()
        if not name:
            continue

        if "timestamp" in dt or dt == "date" or "date" in dt:
            score = 0
            ln = name.lower()
            # prefer "observed"/"occur"/"event" semantics
            if "observ" in ln:
                score -= 50
            if "occur" in ln or "event" in ln:
                score -= 40
            if ln.endswith("_at"):
                score -= 20
            if "open" in ln:
                score -= 15
            if "order" in ln:
                score -= 10
            if "create" in ln:
                score -= 5
            ts_like.append((score, name))

    if not ts_like:
        return None

    ts_like.sort(key=lambda x: x[0])
    return ts_like[0][1]


def _ts_expr(table_alias: str, ts_col: Optional[str]) -> str:
    """Return a safe SQL expression for an optional timestamp column.

    Some raw tables may not have any timestamp/date column. In that case we
    must not reference a non-existent identifier (e.g., the prior fallback to
    "observed_at"). We instead return a typed NULL so the generated SQL still
    parses and can be executed deterministically.
    """

    if not ts_col:
        return "NULL::timestamptz"
    return f"{table_alias}.{_ident(ts_col)}"


def _write(path: Path, sql: str) -> None:
    path.write_text(sql.rstrip() + "\n", encoding="utf-8")


def _cols(cols: list[dict[str, Any]]) -> list[tuple[str, str, bool]]:
    out = []
    for c in cols:
        out.append((c["name"], c["data_type"], bool(c.get("nullable", True))))
    return out


def _mk_dim(table: str, col: str) -> str:
    # dimension table with surrogate key
    return f"""
CREATE TABLE IF NOT EXISTS norm.dim_{table} (
  {table}_sk BIGSERIAL PRIMARY KEY,
  {col} TEXT NOT NULL UNIQUE
);
"""


def _mk_fact_user_activity(cols: list[tuple[str, str, bool]]) -> str:
    # Minimal star schema example for the sample raw_* tables.
    # Assumes planner produced these columns; generator keeps it simple/robust.
    return """
CREATE TABLE IF NOT EXISTS norm.fact_user_activity (
  activity_id BIGINT PRIMARY KEY,
  user_sk BIGINT NOT NULL REFERENCES norm.dim_user(user_sk),
  country_sk BIGINT NOT NULL REFERENCES norm.dim_country(country_sk),
  device_sk BIGINT NOT NULL REFERENCES norm.dim_device(device_sk),
  status_sk BIGINT NOT NULL REFERENCES norm.dim_status(status_sk),
  plan_sk BIGINT NOT NULL REFERENCES norm.dim_plan(plan_sk),
  activity_type_sk BIGINT NOT NULL REFERENCES norm.dim_activity_type(activity_type_sk),
  observed_at TIMESTAMPTZ NOT NULL,
  metric_1 NUMERIC NULL,
  metric_2 NUMERIC NULL
);
"""


def _mk_fact_orders() -> str:
    return """
CREATE TABLE IF NOT EXISTS norm.fact_orders (
  order_id BIGINT PRIMARY KEY,
  user_sk BIGINT NOT NULL REFERENCES norm.dim_user(user_sk),
  country_sk BIGINT NOT NULL REFERENCES norm.dim_country(country_sk),
  product_sk BIGINT NOT NULL REFERENCES norm.dim_product(product_sk),
  order_status_sk BIGINT NOT NULL REFERENCES norm.dim_status(status_sk),
  price NUMERIC NOT NULL,
  quantity INT NOT NULL,
  order_total NUMERIC NOT NULL,
  ordered_at TIMESTAMPTZ NOT NULL
);
"""


def _mk_fact_tickets() -> str:
    return """
CREATE TABLE IF NOT EXISTS norm.fact_support_tickets (
  ticket_id BIGINT PRIMARY KEY,
  user_sk BIGINT NOT NULL REFERENCES norm.dim_user(user_sk),
  country_sk BIGINT NOT NULL REFERENCES norm.dim_country(country_sk),
  issue_type_sk BIGINT NOT NULL REFERENCES norm.dim_issue_type(issue_type_sk),
  agent_sk BIGINT NOT NULL REFERENCES norm.dim_agent(agent_sk),
  priority_sk BIGINT NOT NULL REFERENCES norm.dim_priority(priority_sk),
  status_sk BIGINT NOT NULL REFERENCES norm.dim_status(status_sk),
  opened_at TIMESTAMPTZ NOT NULL,
  closed_at TIMESTAMPTZ NULL
);
"""


def generate_sql(plan: dict[str, Any], out_dir: str = "out/migrations") -> list[str]:
    outp = Path(out_dir)
    outp.mkdir(parents=True, exist_ok=True)

    src_schema = _ident(plan.get("source_schema", "public"))
    norm_schema = _ident(plan.get("target_schema", "norm"))
    bi_schema = _ident(plan.get("bi_schema", "bi"))

    paths: list[str] = []

    # 00 schemas
    p0 = outp / "00_create_schemas.sql"
    _write(
        p0,
        f"""
CREATE SCHEMA IF NOT EXISTS {norm_schema};
CREATE SCHEMA IF NOT EXISTS {bi_schema};
""",
    )
    paths.append(str(p0))

    # 01 dims (based on expected sample columns)
    p1 = outp / "01_create_dims.sql"
    _write(
        p1,
        """
-- Core dimensions
CREATE TABLE IF NOT EXISTS norm.dim_user (
  user_sk BIGSERIAL PRIMARY KEY,
  user_id INT NOT NULL UNIQUE,
  username TEXT NOT NULL,
  email TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS norm.dim_country (
  country_sk BIGSERIAL PRIMARY KEY,
  country TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS norm.dim_device (
  device_sk BIGSERIAL PRIMARY KEY,
  device_type TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS norm.dim_status (
  status_sk BIGSERIAL PRIMARY KEY,
  status_code TEXT NULL,
  status_name TEXT NULL,
  status TEXT NOT NULL,
  UNIQUE (status)
);

CREATE TABLE IF NOT EXISTS norm.dim_plan (
  plan_sk BIGSERIAL PRIMARY KEY,
  plan_code TEXT NOT NULL UNIQUE,
  plan_name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS norm.dim_activity_type (
  activity_type_sk BIGSERIAL PRIMARY KEY,
  activity_type TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS norm.dim_product (
  product_sk BIGSERIAL PRIMARY KEY,
  product_code TEXT NOT NULL UNIQUE,
  product_name TEXT NOT NULL,
  category TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS norm.dim_issue_type (
  issue_type_sk BIGSERIAL PRIMARY KEY,
  issue_type TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS norm.dim_agent (
  agent_sk BIGSERIAL PRIMARY KEY,
  agent_name TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS norm.dim_priority (
  priority_sk BIGSERIAL PRIMARY KEY,
  priority TEXT NOT NULL UNIQUE
);
""",
    )
    paths.append(str(p1))

    # 02 facts
    p2 = outp / "02_create_facts.sql"
    _write(p2, _mk_fact_user_activity([]) + _mk_fact_orders() + _mk_fact_tickets())
    paths.append(str(p2))

    # 03 loads (insert-select) - safe, idempotent-ish (uses ON CONFLICT where possible)
    # Timestamp column names vary across sample datasets; pick them dynamically
    # from schema introspection to avoid hard-coded assumptions (e.g. no observed_at).
    tmap: dict[str, dict[str, Any]] = {
        (t.get("source_table") or t.get("name") or ""): t for t in plan.get("targets", [])
    }
    ts_orders = _pick_ts_column(tmap.get("raw_orders", {}).get("columns", []))
    ts_activity = _pick_ts_column(tmap.get("raw_user_activity", {}).get("columns", []))
    ts_tickets_open = _pick_ts_column(tmap.get("raw_support_tickets", {}).get("columns", []))

    # Safe expressions: if a table has no timestamp-like column, use typed NULL so
    # we never reference a non-existent column in generated SQL.
    ts_orders_expr = _ts_expr("o", ts_orders)
    ts_activity_expr = _ts_expr("a", ts_activity)
    ts_tickets_open_expr = _ts_expr("t", ts_tickets_open)

    # raw_user_activity may or may not contain numeric measure columns.
    activity_cols = {c.get("name") for c in tmap.get("raw_user_activity", {}).get("columns", [])}
    metric_1_expr = "a.metric_1" if "metric_1" in activity_cols else "NULL::numeric"
    metric_2_expr = "a.metric_2" if "metric_2" in activity_cols else "NULL::numeric"

    # Orders: normalize common column-name variants across datasets.
    orders_cols = {c.get("name") for c in tmap.get("raw_orders", {}).get("columns", [])}
    # Status column is sometimes named status, sometimes order_status.
    if "order_status" in orders_cols and "status" in orders_cols:
        orders_status_expr = "COALESCE(o.order_status, o.status, 'UNKNOWN')"
    elif "order_status" in orders_cols:
        orders_status_expr = "COALESCE(o.order_status, 'UNKNOWN')"
    elif "status" in orders_cols:
        orders_status_expr = "COALESCE(o.status, 'UNKNOWN')"
    else:
        orders_status_expr = "'UNKNOWN'"

    # Order total is sometimes precomputed; otherwise derive from price * quantity.
    default_total = "NULL::numeric"
    if "price" in orders_cols and "quantity" in orders_cols:
        default_total = "o.price * o.quantity"
    elif "price" in orders_cols:
        default_total = "o.price"

    if "order_total" in orders_cols:
        orders_total_expr = f"COALESCE(o.order_total, {default_total})"
    elif "total" in orders_cols:
        orders_total_expr = f"COALESCE(o.total, {default_total})"
    elif "amount" in orders_cols:
        orders_total_expr = f"COALESCE(o.amount, {default_total})"
    else:
        orders_total_expr = default_total

    p3 = outp / "03_load_norm.sql"
    _write(
        p3,
        f"""
-- DIM USER
WITH all_users AS (
  SELECT user_id, username, email, {ts_orders_expr} AS last_seen_at
  FROM {src_schema}.raw_orders o
  UNION ALL
  SELECT user_id, username, email, {ts_tickets_open_expr} AS last_seen_at
  FROM {src_schema}.raw_support_tickets t
  UNION ALL
  SELECT user_id, username, email, {ts_activity_expr} AS last_seen_at
  FROM {src_schema}.raw_user_activity a
),
dedup AS (
  SELECT DISTINCT ON (user_id)
    user_id,
    username,
    email
  FROM all_users
  ORDER BY user_id, last_seen_at DESC NULLS LAST
)
INSERT INTO norm.dim_user (user_id, username, email)
SELECT user_id, username, email
FROM dedup
ON CONFLICT (user_id) DO UPDATE
SET username = EXCLUDED.username,
    email = EXCLUDED.email;

-- DIM COUNTRY
INSERT INTO norm.dim_country (country)
SELECT DISTINCT country
FROM {src_schema}.raw_user_activity
ON CONFLICT (country) DO NOTHING;

-- DIM DEVICE
INSERT INTO norm.dim_device (device_type)
SELECT DISTINCT device_type
FROM {src_schema}.raw_user_activity
ON CONFLICT (device_type) DO NOTHING;

-- DIM STATUS (activity)
WITH s AS (
  SELECT
    COALESCE(a.status_name, a.status_code) AS status,
    a.status_code,
    a.status_name,
    {ts_activity_expr} AS last_seen_at
  FROM {src_schema}.raw_user_activity a
  WHERE COALESCE(a.status_name, a.status_code) IS NOT NULL
),
dedup AS (
  SELECT DISTINCT ON (status)
    status,
    status_code,
    status_name
  FROM s
  ORDER BY status,
           last_seen_at DESC NULLS LAST,
           status_name IS NULL,
           status_code IS NULL
)
INSERT INTO norm.dim_status (status_code, status_name, status)
SELECT
  status_code,
  status_name,
  status
FROM dedup
ON CONFLICT (status) DO UPDATE SET
  status_code = COALESCE(EXCLUDED.status_code, norm.dim_status.status_code),
  status_name = COALESCE(EXCLUDED.status_name, norm.dim_status.status_name);

-- DIM PLAN
INSERT INTO norm.dim_plan (plan_code, plan_name)
SELECT DISTINCT ON (a.plan_code)
  a.plan_code,
  a.plan_name
FROM {src_schema}.raw_user_activity a
WHERE a.plan_code IS NOT NULL
ORDER BY a.plan_code, {ts_activity_expr} DESC NULLS LAST
ON CONFLICT (plan_code) DO UPDATE SET plan_name = EXCLUDED.plan_name;

-- DIM ACTIVITY TYPE
INSERT INTO norm.dim_activity_type (activity_type)
SELECT DISTINCT activity_type
FROM {src_schema}.raw_user_activity
ON CONFLICT (activity_type) DO NOTHING;

-- DIM STATUS (orders)
INSERT INTO norm.dim_status (status)
SELECT DISTINCT {orders_status_expr} AS status
FROM {src_schema}.raw_orders o
WHERE {orders_status_expr} IS NOT NULL
ON CONFLICT (status) DO NOTHING;

-- DIM STATUS (tickets)
INSERT INTO norm.dim_status (status)
SELECT DISTINCT status
FROM {src_schema}.raw_support_tickets
WHERE status IS NOT NULL
ON CONFLICT (status) DO NOTHING;

-- FACT USER ACTIVITY
INSERT INTO norm.fact_user_activity (
  activity_id, user_sk, country_sk, device_sk, status_sk, plan_sk, activity_type_sk, observed_at, metric_1, metric_2
)
SELECT
  a.activity_id,
  u.user_sk,
  c.country_sk,
  d.device_sk,
  s.status_sk,
  p.plan_sk,
  at.activity_type_sk,
  COALESCE({ts_activity_expr}, NOW()) AS observed_at,
  {metric_1_expr},
  {metric_2_expr}
FROM {src_schema}.raw_user_activity a
JOIN norm.dim_user u ON u.user_id = a.user_id
JOIN norm.dim_country c ON c.country = a.country
JOIN norm.dim_device d ON d.device_type = a.device_type
JOIN norm.dim_status s ON s.status = COALESCE(a.status_name, a.status_code)
JOIN norm.dim_plan p ON p.plan_code = a.plan_code
JOIN norm.dim_activity_type at ON at.activity_type = a.activity_type
ON CONFLICT (activity_id) DO NOTHING;

-- ORDERS dims
INSERT INTO norm.dim_product (product_code, product_name, category)
SELECT DISTINCT ON (product_code)
  o.product_code,
  o.product_name,
  o.category
FROM {src_schema}.raw_orders o
ORDER BY o.product_code, {ts_orders_expr} DESC NULLS LAST
ON CONFLICT (product_code) DO UPDATE
SET product_name = EXCLUDED.product_name,
    category = EXCLUDED.category;

-- FACT ORDERS
INSERT INTO norm.fact_orders (
  order_id, user_sk, country_sk, product_sk, order_status_sk, price, quantity, order_total, ordered_at
)
SELECT
  o.order_id,
  u.user_sk,
  c.country_sk,
  pr.product_sk,
  st.status_sk,
  o.price,
  o.quantity,
  {orders_total_expr},
  COALESCE({ts_orders_expr}, NOW()) AS ordered_at
FROM {src_schema}.raw_orders o
JOIN norm.dim_user u ON u.user_id = o.user_id
JOIN norm.dim_country c ON c.country = o.country
JOIN norm.dim_product pr ON pr.product_code = o.product_code
JOIN norm.dim_status st ON st.status = {orders_status_expr}
ON CONFLICT (order_id) DO NOTHING;

-- TICKETS dims
INSERT INTO norm.dim_issue_type (issue_type)
SELECT DISTINCT issue_type FROM {src_schema}.raw_support_tickets
ON CONFLICT (issue_type) DO NOTHING;

INSERT INTO norm.dim_agent (agent_name)
SELECT DISTINCT agent_name FROM {src_schema}.raw_support_tickets
ON CONFLICT (agent_name) DO NOTHING;

INSERT INTO norm.dim_priority (priority)
SELECT DISTINCT priority FROM {src_schema}.raw_support_tickets
ON CONFLICT (priority) DO NOTHING;

INSERT INTO norm.dim_status (status)
SELECT DISTINCT status FROM {src_schema}.raw_support_tickets
ON CONFLICT (status) DO NOTHING;

-- FACT TICKETS
INSERT INTO norm.fact_support_tickets (
  ticket_id, user_sk, country_sk, issue_type_sk, agent_sk, priority_sk, status_sk, opened_at, closed_at
)
SELECT
  t.ticket_id,
  u.user_sk,
  c.country_sk,
  it.issue_type_sk,
  ag.agent_sk,
  pr.priority_sk,
  st.status_sk,
  COALESCE({ts_tickets_open_expr}, NOW()) AS opened_at,
  t.closed_at
FROM {src_schema}.raw_support_tickets t
JOIN norm.dim_user u ON u.user_id = t.user_id
JOIN norm.dim_country c ON c.country = t.country
JOIN norm.dim_issue_type it ON it.issue_type = t.issue_type
JOIN norm.dim_agent ag ON ag.agent_name = t.agent_name
JOIN norm.dim_priority pr ON pr.priority = t.priority
JOIN norm.dim_status st ON st.status = t.status
ON CONFLICT (ticket_id) DO NOTHING;
""",
    )
    paths.append(str(p3))

    # 04 BI views
    p4 = outp / "04_create_bi_views.sql"
    _write(
        p4,
        f"""
CREATE OR REPLACE VIEW {bi_schema}.v_user_activity AS
SELECT
  f.activity_id,
  u.user_id,
  u.username,
  u.email,
  c.country,
  d.device_type,
  p.plan_code,
  p.plan_name,
  at.activity_type,
  f.observed_at,
  f.metric_1,
  f.metric_2
FROM {norm_schema}.fact_user_activity f
JOIN {norm_schema}.dim_user u ON u.user_sk = f.user_sk
JOIN {norm_schema}.dim_country c ON c.country_sk = f.country_sk
JOIN {norm_schema}.dim_device d ON d.device_sk = f.device_sk
JOIN {norm_schema}.dim_plan p ON p.plan_sk = f.plan_sk
JOIN {norm_schema}.dim_activity_type at ON at.activity_type_sk = f.activity_type_sk;

CREATE OR REPLACE VIEW {bi_schema}.v_orders AS
SELECT
  o.order_id,
  u.user_id,
  u.username,
  c.country,
  pr.product_code,
  pr.product_name,
  pr.category,
  st.status AS order_status,
  o.price,
  o.quantity,
  {orders_total_expr},
  o.ordered_at
FROM {norm_schema}.fact_orders o
JOIN {norm_schema}.dim_user u ON u.user_sk = o.user_sk
JOIN {norm_schema}.dim_country c ON c.country_sk = o.country_sk
JOIN {norm_schema}.dim_product pr ON pr.product_sk = o.product_sk
JOIN {norm_schema}.dim_status st ON st.status_sk = o.order_status_sk;

CREATE OR REPLACE VIEW {bi_schema}.v_support_tickets AS
SELECT
  t.ticket_id,
  u.user_id,
  u.username,
  c.country,
  it.issue_type,
  ag.agent_name,
  pr.priority,
  st.status,
  t.opened_at,
  t.closed_at
FROM {norm_schema}.fact_support_tickets t
JOIN {norm_schema}.dim_user u ON u.user_sk = t.user_sk
JOIN {norm_schema}.dim_country c ON c.country_sk = t.country_sk
JOIN {norm_schema}.dim_issue_type it ON it.issue_type_sk = t.issue_type_sk
JOIN {norm_schema}.dim_agent ag ON ag.agent_sk = t.agent_sk
JOIN {norm_schema}.dim_priority pr ON pr.priority_sk = t.priority_sk
JOIN {norm_schema}.dim_status st ON st.status_sk = t.status_sk;
""",
    )
    paths.append(str(p4))

    return paths
