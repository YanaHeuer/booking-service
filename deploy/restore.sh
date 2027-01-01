#!/bin/sh
# Usage: restore.sh FILE. Replaces the contents of $PGDATABASE. Stop the API first.
set -eu
[ -f "${1:-}" ] || { echo "usage: restore.sh FILE" >&2; exit 2; }
pg_restore --clean --if-exists --no-owner --single-transaction --exit-on-error \
    --dbname="$PGDATABASE" "$1"
echo "restored: $1"
