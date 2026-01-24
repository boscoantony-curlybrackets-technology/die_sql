# src/die/planner.py
from __future__ import annotations

from typing import Any


def _normalize_profile_tables(profile_json: dict[str, Any]) -> dict[str, Any]:
    """
    Support multiple profile formats:
      A) legacy: {"tables": [{"table": "...", ...}, ...]}
      B) current: {"tables": {"table_name": {...}, ...}}
    Returns a dict keyed by table name.
    """
    tables = profile_json.get("tables", {})
    if isinstance(tables, dict):
        return tables

    if isinstance(tables, list):
        out: dict[str, Any] = {}
        for t in tables:
            if not isinstance(t, dict):
                continue
            name = t.get("table") or t.get("name")
            if not name:
                continue
            out[str(name)] = t
        return out

    return {}


def build_plan(schema_json: dict[str, Any], profile_json: dict[str, Any]) -> dict[str, Any]:
    """
    Build a normalization plan from introspected schema + lightweight profile.
    This is intentionally heuristic-driven (lightweight) and designed to be safe:
      - does not alter source tables
      - produces new schemas (norm, bi)
    """
    prof = _normalize_profile_tables(profile_json)

    plan: dict[str, Any] = {
        "version": 1,
        "source_schema": schema_json.get("schema", "public"),
        "targets": [],
    }

    for t in schema_json.get("tables", []):
        tname = t.get("name")
        if not tname or not str(tname).startswith("raw_"):
            continue

        cols = t.get("columns", [])
        rowcount = 0
        p = prof.get(tname)
        if isinstance(p, dict):
            rowcount = int(p.get("rowcount", 0) or 0)

        plan["targets"].append(
            {
                "source_table": tname,
                "rowcount": rowcount,
                "columns": cols,
            }
        )

    return plan
