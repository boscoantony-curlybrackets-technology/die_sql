#!/usr/bin/env bash
set -euo pipefail

echo "=== DIE (Decision Intelligence Engine) macOS bootstrap ==="

# Configurable defaults
PG_VERSION="${PG_VERSION:-16}"
PG_USER="${PG_USER:-die_user}"
PG_PASS="${PG_PASS:-die_pass}"
PG_DB="${PG_DB:-die_db}"
HOST="${HOST:-localhost}"
PORT="${PORT:-5432}"

# Ensure brew
if ! command -v brew >/dev/null 2>&1; then
  echo "Installing Homebrew..."
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
  eval "$(/opt/homebrew/bin/brew shellenv)"
else
  # Ensure brew env on Apple Silicon
  if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  fi
fi

echo "Installing Python and PostgreSQL..."
brew update
brew install "python@3.12" || true
brew install "postgresql@${PG_VERSION}" || true
brew link "python@3.12" --force || true
brew link "postgresql@${PG_VERSION}" --force || true

echo "Starting PostgreSQL service..."
brew services start "postgresql@${PG_VERSION}" || true
sleep 3

# Create DB/user (idempotent)
echo "Creating database and user (idempotent)..."
psql postgres -v ON_ERROR_STOP=1 <<SQL || true
DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '${PG_USER}') THEN
    CREATE ROLE ${PG_USER} LOGIN PASSWORD '${PG_PASS}';
  END IF;
END $$;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = '${PG_DB}') THEN
    CREATE DATABASE ${PG_DB} OWNER ${PG_USER};
  END IF;
END $$;

GRANT ALL PRIVILEGES ON DATABASE ${PG_DB} TO ${PG_USER};
SQL

export DIE_DSN="postgresql://${PG_USER}:${PG_PASS}@${HOST}:${PORT}/${PG_DB}"
echo "export DIE_DSN=\"${DIE_DSN}\"" >> ~/.zshrc || true

echo "Setting up Python environment..."
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -U pip
pip install -e ".[dev]"

echo "Generating sample data and normalized schemas..."
die sample init --dsn "$DIE_DSN"
die sample seed --dsn "$DIE_DSN" --rows 20000
die normalize all --dsn "$DIE_DSN"

echo "Bootstrap complete."
echo "Start the API with: die serve --dsn \"$DIE_DSN\" --host 0.0.0.0 --port 8080"
