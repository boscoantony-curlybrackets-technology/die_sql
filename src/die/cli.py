# src/die/cli.py
from __future__ import annotations

import asyncio
import importlib
import os
from typing import Optional

import typer

from die.debug import configure as configure_debug
from die.debug import logger
from die.debug import mask_dsn
from die.debug import step
from die.sample import init_sample, seed_sample

app = typer.Typer(help="DIE (Decision Intelligence Engine) CLI")


def _env_flag(name: str) -> bool:
    v = os.environ.get(name, "").strip().lower()
    return v in {"1", "true", "t", "yes", "y", "on"}


@app.callback()
def _global_options(
    debug: bool = typer.Option(
        False,
        "--debug/--no-debug",
        help="Enable verbose debug logs (or set DIE_DEBUG=1).",
    ),
    trace: bool = typer.Option(
        False,
        "--trace",
        help="Print a Python stack trace at the start of each major step (or set DIE_TRACE=1).",
    ),
    sql_debug: bool = typer.Option(
        False,
        "--sql-debug",
        help="Log full SQL statements as they execute (very verbose; or set DIE_SQL_DEBUG=1).",
    ),
) -> None:
    """Global options applied to all commands."""

    debug = debug or _env_flag("DIE_DEBUG")
    trace = trace or _env_flag("DIE_TRACE")
    sql_debug = sql_debug or _env_flag("DIE_SQL_DEBUG")

    configure_debug(debug=debug, trace=trace, sql=sql_debug)
    if debug:
        logger.debug(
            "Debug enabled (trace=%s, sql_debug=%s).", trace, sql_debug
        )


def _dsn(dsn: Optional[str]) -> str:
    v = (dsn or os.environ.get("DIE_DSN", "")).strip()
    if not v:
        raise typer.BadParameter("Missing DSN. Pass --dsn or set DIE_DSN.")
    return v


def _import_first(candidates: list[str]):
    last_err: Optional[Exception] = None
    for mod in candidates:
        try:
            return importlib.import_module(mod)
        except Exception as e:
            last_err = e
    raise ModuleNotFoundError(
        "Could not import any of these modules:\n  - "
        + "\n  - ".join(candidates)
        + f"\nLast error: {last_err}"
    )


@app.command("serve")
def serve(
    dsn: Optional[str] = typer.Option(None, "--dsn"),
    host: str = typer.Option("127.0.0.1", "--host"),
    port: int = typer.Option(8080, "--port"),
):
    dsn_val = _dsn(dsn)
    server_mod = _import_first(["die.api.server"])

    run_fn = getattr(server_mod, "run_server", None)
    if not callable(run_fn):
        raise RuntimeError("die.api.server must expose run_server(dsn, host, port)")

    run_fn(dsn=dsn_val, host=host, port=port)


sample_app = typer.Typer()
app.add_typer(sample_app, name="sample")


@sample_app.command("init")
def sample_init(
    dsn: Optional[str] = typer.Option(None, "--dsn"),
    schema: str = typer.Option("public", "--schema"),
):
    asyncio.run(init_sample(dsn=_dsn(dsn), schema=schema))
    typer.echo("Sample tables created")


@sample_app.command("seed")
def sample_seed(
    dsn: Optional[str] = typer.Option(None, "--dsn"),
    schema: str = typer.Option("public", "--schema"),
    rows: int = typer.Option(20000, "--rows"),
):
    asyncio.run(seed_sample(dsn=_dsn(dsn), schema=schema, rows=rows))
    typer.echo(f"Seeded ~{rows} activity rows")


normalize_app = typer.Typer(
    help="Normalize source tables into a star schema",
    no_args_is_help=True,
    invoke_without_command=True,
)
app.add_typer(normalize_app, name="normalize")


@normalize_app.callback()
def normalize_callback(
    ctx: typer.Context,
    dsn: str = typer.Option(
        None,
        "--dsn",
        help="Postgres DSN, e.g. postgresql://user@localhost:5432/db",
        envvar="DIE_DSN",
    ),
    source_schema: str = typer.Option(
        "public",
        "--source-schema",
        help="Schema containing raw_* tables",
        envvar="DIE_SOURCE_SCHEMA",
    ),
) -> None:
    """If called without a subcommand, default to `normalize all`."""
    if ctx.invoked_subcommand is None:
        if not dsn:
            raise typer.BadParameter("Missing --dsn (or set DIE_DSN)")
        normalize_all_cmd(dsn=dsn, source_schema=source_schema)


@normalize_app.command("all")
def normalize_all_cmd(
    dsn: Optional[str] = typer.Option(None, "--dsn"),
    source_schema: str = typer.Option("public", "--source-schema"),
):
    dsn_val = _dsn(dsn)

    from die.introspect import introspect_schema
    from die.profile import profile_schema
    from die.planner import build_plan
    from die.generate import generate_sql
    from die.apply import apply_migrations

    with step(
        "introspect_schema",
        dsn=mask_dsn(dsn_val),
        source_schema=source_schema,
    ):
        schema_json = introspect_schema(dsn_val, source_schema)

    with step(
        "profile_schema",
        dsn=mask_dsn(dsn_val),
        source_schema=source_schema,
    ):
        profile_json = profile_schema(dsn_val, source_schema)

    with step("build_plan"):
        plan = build_plan(schema_json=schema_json, profile_json=profile_json)

    logger.debug(
        "Plan targets: %s",
        [t.get("source_table") for t in plan.get("targets", [])],
    )

    with step("generate_sql", out_dir="out/migrations"):
        paths = generate_sql(plan=plan, out_dir="out/migrations")

    logger.debug("Generated migration files: %s", paths)

    with step(
        "apply_migrations",
        dsn=mask_dsn(dsn_val),
        migrations=len(paths),
    ):
        apply_migrations(dsn=dsn_val, paths=paths)

    typer.echo("Done. norm + bi created. Migrations at out/migrations")


@app.command("normalize-all")
def normalize_all_alias(
    dsn: Optional[str] = typer.Option(None, "--dsn"),
    source_schema: str = typer.Option("public", "--source-schema"),
) -> None:
    """Backwards-compatible alias for `die normalize all`."""
    normalize_all_cmd(dsn=dsn, source_schema=source_schema)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
