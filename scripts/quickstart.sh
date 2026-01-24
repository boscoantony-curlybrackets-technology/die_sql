#!/usr/bin/env bash
set -euo pipefail

: "${DIE_DSN:?Set DIE_DSN, e.g. postgresql://postgres:postgres@localhost:5432/postgres}"

die sample init --dsn "$DIE_DSN"
die sample seed --dsn "$DIE_DSN" --rows 20000
die normalize all --dsn "$DIE_DSN"
echo "Run: die serve --dsn "$DIE_DSN" --port 8080"
