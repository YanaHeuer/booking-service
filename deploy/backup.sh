#!/bin/sh
# Usage: backup.sh [once]. Connection settings come from the PG* variables.
set -eu
dir="${BACKUP_DIR:-/backups}"

backup() {
    file="$dir/booking-$(date -u +%Y%m%dT%H%M%SZ).dump"
    pg_dump --format=custom --file="$file.tmp"
    pg_restore --list "$file.tmp" >/dev/null  # readable archive
    mv "$file.tmp" "$file"
    echo "backup written: $file"
    find "$dir" -name 'booking-*.dump' -mtime +"${BACKUP_KEEP_DAYS:-14}" -delete
    psql -qc "DELETE FROM rate_limits WHERE window_start < now() - interval '1 day';
              DELETE FROM refresh_tokens WHERE expires_at < now();"
}

if [ "${1:-}" = once ]; then
    backup
    exit 0
fi
while true; do
    if (backup); then sleep 86400; else echo "BACKUP FAILED" >&2; sleep 600; fi
done
