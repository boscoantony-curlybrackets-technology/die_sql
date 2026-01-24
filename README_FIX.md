# die – Quickstart

## Install
```bash
python -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
```

## Run
```bash
die normalize --dsn "postgresql://bosco@localhost:5432/die_db" --source-schema public
```

Or:
```bash
die normalize all --dsn "postgresql://bosco@localhost:5432/die_db" --source-schema public
```
