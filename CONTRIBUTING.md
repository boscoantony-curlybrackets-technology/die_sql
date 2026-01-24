# Contributing to DIE — Decision Intelligence Engine

## Development setup
```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
```

## Run checks
```bash
ruff check .
pytest -q
```

## How to contribute
1. Open an issue describing the problem or proposal.
2. Fork the repository and create a feature branch.
3. Add tests for any behavioral changes.
4. Submit a PR with a clear description and example outputs.

## Project conventions
- **Non-destructive**: never modify source schemas/tables.
- Prefer deterministic rules; ML/AI assistance must be optional and explainable.
- Ensure all generated SQL is idempotent (`IF NOT EXISTS`, `CREATE OR REPLACE`, etc.)
