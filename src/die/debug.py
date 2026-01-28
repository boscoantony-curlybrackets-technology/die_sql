"""Debug/trace utilities used across the project.

This project is often used in learning contexts. When things succeed, users still
want visibility into *what ran* and *in what order*. The helpers here provide a
simple, dependency-light way to enable verbose pipeline logs.

Key ideas:
  - `configure()` sets up logging (Rich when available).
  - `step()` is a context manager that logs start/end + duration.
  - `CONFIG.sql` optionally logs SQL being executed (very noisy).

Security note: we redact passwords in DSNs before logging.
"""

from __future__ import annotations

import logging
import os
import sys
import time
import traceback
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Iterator, Optional
from urllib.parse import urlsplit, urlunsplit


@dataclass
class DebugConfig:
    enabled: bool = False
    trace: bool = False
    sql: bool = False


CONFIG = DebugConfig()


def _truthy_env(name: str) -> bool:
    v = os.getenv(name, "").strip().lower()
    return v in {"1", "true", "yes", "y", "on"}


def mask_dsn(dsn: str) -> str:
    """Redact passwords in DSNs.

    Examples:
        postgresql://user:pass@localhost:5432/db -> postgresql://user:***@localhost:5432/db
    """

    try:
        parts = urlsplit(dsn)
        # If urlsplit can't parse it, keep it unchanged.
        if not parts.scheme or not parts.netloc:
            return dsn

        # urlsplit exposes username/password/hostname/port via properties.
        if parts.password is None:
            return dsn

        host = parts.hostname or ""
        if parts.port:
            host = f"{host}:{parts.port}"
        user = parts.username or ""

        # Preserve presence/absence of username.
        if user:
            netloc = f"{user}:***@{host}"
        else:
            netloc = host

        return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    except Exception:
        return dsn


def configure(*, debug: bool = False, trace: bool = False, sql: bool = False) -> None:
    """Configure logging for the `die` command-line and library.

    Precedence:
      1) Explicit args passed to this function.
      2) Environment variables:
         - DIE_DEBUG=1
         - DIE_TRACE=1
         - DIE_SQL_DEBUG=1
    """

    debug = bool(debug) or _truthy_env("DIE_DEBUG")
    trace = bool(trace) or _truthy_env("DIE_TRACE")
    sql = bool(sql) or _truthy_env("DIE_SQL_DEBUG")

    CONFIG.enabled = debug
    CONFIG.trace = trace
    CONFIG.sql = sql

    level = logging.DEBUG if debug else logging.INFO

    handlers: list[logging.Handler] = []
    try:
        # Rich makes logs + exceptions much easier to read.
        from rich.logging import RichHandler  # type: ignore

        handlers.append(
            RichHandler(
                rich_tracebacks=trace,
                show_time=debug,
                show_path=debug,
            )
        )
    except Exception:
        handlers.append(logging.StreamHandler(sys.stderr))

    # NOTE: basicConfig is a no-op if logging is already configured. To keep
    # behavior predictable, we set the root level and attach handlers if missing.
    root = logging.getLogger()
    root.setLevel(level)

    if not root.handlers:
        for h in handlers:
            root.addHandler(h)

    # Ensure our project logger is at the desired level.
    logging.getLogger("die").setLevel(level)


logger = logging.getLogger("die")


def _fmt_fields(fields: dict[str, Any]) -> str:
    if not fields:
        return ""
    parts: list[str] = []
    for k, v in fields.items():
        parts.append(f"{k}={v}")
    return " " + " ".join(parts)


@contextmanager
def step(name: str, **fields: Any) -> Iterator[None]:
    """Log a start/end boundary around an action.

    In debug mode, also logs duration. In trace mode, prints a short call stack.
    """

    start = time.perf_counter()

    if CONFIG.enabled:
        logger.debug("START %s%s", name, _fmt_fields(fields))
        if CONFIG.trace:
            # Keep it short; long stacks are noisy and slow.
            stack = "".join(traceback.format_stack(limit=12))
            logger.debug("TRACE (%s)\n%s", name, stack)

    try:
        yield
    except Exception:
        # Always include a traceback when something fails.
        logger.exception("FAILED %s%s", name, _fmt_fields(fields))
        raise
    finally:
        if CONFIG.enabled:
            dur = time.perf_counter() - start
            logger.debug("END   %s (%.3fs)", name, dur)


def log_sql(sql_text: str, *, source: Optional[str] = None) -> None:
    """Optionally log SQL being executed.

    - If CONFIG.sql is True: logs the full SQL text (can be very verbose).
    - Otherwise (debug enabled): logs only byte length.
    """

    if not (CONFIG.enabled or CONFIG.sql):
        return

    tag = f"SQL[{source}]" if source else "SQL"
    if CONFIG.sql:
        logger.debug("%s:\n%s", tag, (sql_text or "").strip())
    else:
        logger.debug("%s: %d bytes", tag, len(sql_text or ""))
