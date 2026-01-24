# DIE — Decision Intelligence Engine

DIE (Decision Intelligence Engine) is a **non-destructive** pipeline that converts operational PostgreSQL tables into a
**normalized, BI-ready and AI-consumable** analytical model — without modifying source systems.

It includes:
- A CLI to introspect, profile, plan, generate, and apply a normalized model (`norm` schema)
- A BI view layer (`bi` schema) for tools like Power BI, Tableau, Looker, etc.
- A read-only FastAPI service to expose `norm.*` and `bi.*` to downstream BI and AI applications

## Quickstart (local)

### 1) Install
```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
```

### 2) Set DSN
```bash
export DIE_DSN="postgresql://postgres:postgres@localhost:5432/postgres"
```

### 3) Create sample data + normalize
```bash
die sample init
die sample seed --rows 20000
die normalize all
```

### 4) Serve the API
```bash
die serve --host 0.0.0.0 --port 8080
```

Open:
- http://localhost:8080/docs

## Safety & Integrity
- Source tables are never altered.
- New objects are created under `norm` and `bi`.
- Lineage columns are preserved as `source_*` fields in facts for auditability.

## One-command macOS bootstrap
From the repository root:
```bash
bash scripts/bootstrap_mac.sh
```

## Repository docs
- `docs/architecture.md`
- `docs/normalization-rules.md`
- `docs/api.md`
- `docs/troubleshooting.md`
