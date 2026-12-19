#!/usr/bin/env bash

set -Eeuo pipefail
umask 077

backup_dir=/var/backups/homelab-inventory

temporary=$(mktemp "$backup_dir/.inventory-XXXXXX")
trap 'rm -f -- "$temporary"' EXIT

echo "[INFO] Waiting for PostgreSQL"

for attempt in {1..30}; do
    if docker exec homelab-inventory-db-1 \
        pg_isready -U inventory_admin \
        -d homelab_inventory > /dev/null 2>&1; then
        break
    fi

    sleep 2
done

docker exec homelab-inventory-db-1 \
    pg_isready -U inventory_admin \
    -d homelab_inventory

echo "[INFO] Starting production backup"

docker exec homelab-inventory-db-1 \
    pg_dump \
    -U inventory_admin \
    -d homelab_inventory \
    -Fc > "$temporary"

test -s "$temporary"

docker exec -i homelab-inventory-db-1 \
    pg_restore --list < "$temporary" > /dev/null

filename="${temporary##*/}"

backup="$backup_dir/inventory-$(date +%Y%m%d-%H%M%S)-${filename##*-}.dump"

ln -- "$temporary" "$backup"

echo "[OK] Production backup completed"
ls -lh "$backup"

find "$backup_dir" \
    -maxdepth 1 \
    -type f \
    -name 'inventory-????????-??????-??????.dump' \
    ! -samefile "$backup" \
    -mtime +13 \
    -delete -print

echo "[OK] Retention completed"
