#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

PROJECT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/homelab-inventory}"

cd "$PROJECT_DIR"

mkdir -p "$BACKUP_DIR"
chmod 700 "$BACKUP_DIR"

timestamp="$(date +%Y%m%d-%H%M%S)"

temporary="$(mktemp "$BACKUP_DIR/.inventory-${timestamp}-XXXXXX")"

trap 'rm -f -- "$temporary"' EXIT

filename="${temporary##*/}"
backup="$BACKUP_DIR/${filename#.}.dump"

echo "[INFO] Starting PostgreSQL backup"

docker compose -p homelab-inventory \
    exec -T db pg_dump \
    -U inventory_admin \
    -d homelab_inventory \
    -Fc > "$temporary"

test -s "$temporary"

echo "[INFO] Validating backup archive"

docker compose -p homelab-inventory \
    exec -T db pg_restore \
    --list < "$temporary" > /dev/null

ln -- "$temporary" "$backup"

echo "[OK] Backup completed"
ls -lh "$backup"

echo "[INFO] Applying 14-day backup retention"

find "$BACKUP_DIR" \
    -maxdepth 1 \
    -type f \
    -name 'inventory-????????-??????-??????.dump' \
    ! -samefile "$backup" \
    -mtime +13 \
    -delete -print

echo "[OK] Backup retention completed"
