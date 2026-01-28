# die — Postgres Normalizer + BI Views + API

`die` is a small, opinionated pipeline that takes “raw” tables in a PostgreSQL schema (e.g. `public.raw_*`),
generates a dimensional/normalized layer in `norm`, creates BI-friendly views in `bi`, and can expose the
results via a lightweight FastAPI service.

At a high level, it does:

1. **Introspect** the source schema (tables + columns + types).
2. **Profile** the source schema (rowcounts + column list, used for simple heuristics).
3. **Build a plan** that decides what to generate.
4. **Generate SQL migrations** (`out/migrations/*.sql`) for:
   - schemas (`norm`, `bi`)
   - dimension tables (`norm.dim_*`)
   - fact tables (`norm.fact_*`)
   - load/upsert statements to populate the dimensional model
   - BI views in `bi`
5. **Apply migrations** (optional, enabled by default in the CLI).
6. **Serve an API** to explore dimensions, facts, and views (optional).

---

## Tech stack

**Runtime**
- **Python**: `>= 3.9`
- **PostgreSQL**: tested with modern Postgres (14+ recommended)

**CLI**
- **Typer** (Click-based CLI framework)
- **Rich** (pretty tracebacks + output)

**Database connectivity**
- **psycopg (v3)**: schema introspection and applying generated SQL migrations
- **asyncpg**: FastAPI server connection pool

**SQL generation**
- **Jinja2**: SQL templating

**API**
- **FastAPI**: REST API
- **Uvicorn**: ASGI server
- **Pydantic**: request/response models + validation

**Configuration**
- **python-dotenv**: optional `.env` support for local development

---

## Repository layout

```
src/die/
  api/             # FastAPI server + handlers
  cli.py           # CLI entrypoints (typer)
  introspect.py    # schema introspection
  profile.py       # rowcount + column profiling
  planner.py       # build a generation plan from schema + profile
  generate.py      # generate SQL migrations
  apply.py         # apply generated SQL migrations to Postgres
  sample.py        # create + seed sample raw tables (demo)
```

---

## Prerequisites

1. A running PostgreSQL instance
2. A database you can connect to (example below uses `die_db`)
3. Python 3.9+ and `pip`

---

## Installation

From the project root:

```bash
python -m venv .venv
source .venv/bin/activate

pip install -U pip
pip install -e ".[dev]"
```

This installs the `die` CLI entrypoint.

---

## Configuration (DSN)

You can pass the DSN on the command line or via environment variable.

### Option A — environment variable

```bash
export DIE_DSN="postgresql://USER@localhost:5432/die_db"
```

### Debug / trace environment variables (optional)

If you want visibility into what ran *when the pipeline succeeds*, enable debug
logging and (optionally) SQL + stack traces.

```bash
# High-level pipeline logs (recommended)
export DIE_DEBUG=1

# Log full SQL statements being executed (very verbose)
export DIE_SQL_DEBUG=1

# Include Python stack traces for major pipeline steps (noisy)
export DIE_TRACE=1
```

### Option B — CLI flag

Use `--dsn "postgresql://..."` on commands that accept it.

---

## Quick start (with sample data)

This is the recommended “happy path” to verify everything end-to-end.

### 1) Create sample raw tables

```bash
die sample init --dsn "$DIE_DSN" --schema public
```

### 2) Seed sample data

```bash
die sample seed --dsn "$DIE_DSN" --schema public --rows 20000
```

This creates and populates:

- `public.raw_orders`
- `public.raw_support_tickets`
- `public.raw_user_activity`

### 3) Normalize (generate + apply)

The simplest command is:

```bash
die normalize --dsn "$DIE_DSN" --source-schema public
```

Equivalent options:

```bash
die normalize all --dsn "$DIE_DSN" --source-schema public
# or (legacy alias)
die normalize-all --dsn "$DIE_DSN" --source-schema public
```

#### Debug mode examples

```bash
# Recommended: shows each pipeline step + each migration file being applied
die --debug normalize all --dsn "$DIE_DSN" --source-schema public

# Also print SQL text being executed (can be thousands of lines)
die --debug --sql-debug normalize all --dsn "$DIE_DSN" --source-schema public

# Also print Python stack traces for each major step
die --debug --trace normalize all --dsn "$DIE_DSN" --source-schema public
```

By default this:
- writes migrations into `out/migrations/`
- applies them to the database

You should end up with:
- schema `norm` (dimension + fact tables)
- schema `bi` (views)

### 4) Run the API server

```bash
die serve --dsn "$DIE_DSN" --host 127.0.0.1 --port 8080
```

---

## What gets created in Postgres

### Schemas
- `norm` — dimensional model
- `bi` — convenience views for dashboards / ad-hoc queries

### Dimensional model (examples)

Dimensions (examples):
- `norm.dim_user`
- `norm.dim_country`
- `norm.dim_device`
- `norm.dim_status`
- `norm.dim_plan`

Facts (examples):
- `norm.fact_orders`
- `norm.fact_support_tickets`
- `norm.fact_user_activity`

### Notes on idempotency

The generated SQL is designed to be re-runnable:
- schemas/tables are created with `IF NOT EXISTS`
- loads use `INSERT ... ON CONFLICT ...` semantics
- “latest record per key” loads use `DISTINCT ON (key) ... ORDER BY <timestamp> DESC` to avoid
  `CardinalityViolation` errors when multiple candidate rows share the same key in a single insert.

---

## API endpoints

When the server is running on `http://127.0.0.1:8080`:

- `GET /health`  
  Basic health check.

- `GET /meta/tables`  
  List what the API can serve.

- `GET /views/{name}?limit=100&offset=0`  
  Fetch rows from a whitelisted view or table name (validated for safety).

- `GET /views/{name}/schema`  
  Get column metadata for the given view/table name.

Example:

```bash
curl http://127.0.0.1:8080/health
curl "http://127.0.0.1:8080/meta/tables"
curl "http://127.0.0.1:8080/views/orders_by_category?limit=25"
```

---

## Common commands

```bash
die --help
die normalize --help
die sample --help
die serve --help
```

---

## Publishing this project to GitHub

This chat environment cannot push to GitHub directly, but you can publish it in a few commands.

### Option A — GitHub CLI (`gh`) (recommended)

1) Install and authenticate `gh` (once):  
`gh auth login`

2) From your project directory:

```bash
git init
git add -A
git commit -m "Initial commit"

gh repo create <new-repo-name> --public --source=. --remote=origin --push
```

### Option B — Create repo in the GitHub UI

1) Create a new empty repo on GitHub (no README, no .gitignore, no license).
2) Then:

```bash
git init
git add -A
git commit -m "Initial commit"

git remote add origin git@github.com:<your-org-or-user>/<new-repo-name>.git
git branch -M main
git push -u origin main
```

---

## License

See `LICENSE`.
