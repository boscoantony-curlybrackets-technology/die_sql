#!/usr/bin/env bash
set -euo pipefail

: "${DIE_DSN:?Set DIE_DSN}"

psql "$DIE_DSN" -v ON_ERROR_STOP=1 <<'SQL'
DROP SCHEMA IF EXISTS bi CASCADE;
DROP SCHEMA IF EXISTS norm CASCADE;
DROP TABLE IF EXISTS public.raw_user_activity CASCADE;
DROP TABLE IF EXISTS public.raw_orders CASCADE;
DROP TABLE IF EXISTS public.raw_support_tickets CASCADE;
SQL

echo "Reset complete."
