#!/usr/bin/env bash
# Create a PostgreSQL custom-format dump for ABsquareHR.
# Restore drill (run on a disposable database, never against production):
#   createdb absquarehr_restore_drill
#   pg_restore --clean --if-exists --no-owner --dbname=absquarehr_restore_drill "$DUMP"
#   psql "$RESTORE_URL" -c "SELECT count(*) FROM tenants;"
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_DIR="${BACKUP_DIR:-$ROOT_DIR/var/backups}"
mkdir -p "$OUT_DIR"

RAW_URL="${MIGRATION_DATABASE_URL:-${DATABASE_URL:-}}"
if [[ -z "$RAW_URL" ]]; then
  echo "Set MIGRATION_DATABASE_URL or DATABASE_URL before running a backup." >&2
  exit 1
fi

PG_URL="${RAW_URL/postgresql+asyncpg:/postgresql:}"
DUMP_PATH="$OUT_DIR/absquarehr-$STAMP.dump"

pg_dump --format=custom --no-owner --file="$DUMP_PATH" "$PG_URL"
echo "Wrote $DUMP_PATH"
echo "Keep dumps off the application disk and rehearse restore before relying on them."
