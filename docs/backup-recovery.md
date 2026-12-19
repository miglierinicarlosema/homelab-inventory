# PostgreSQL Backup and Disaster Recovery

## Backup

Backups are stored outside the Git repository.

From the project directory, run:

    (
        set -e
        umask 077
        mkdir -p "$HOME/backups/homelab-inventory"

        backup="$HOME/backups/homelab-inventory/inventory-$(date +%Y%m%d-%H%M%S).dump"

        docker compose exec -T db pg_dump \
            -U inventory_admin \
            -d homelab_inventory \
            -Fc > "$backup"

        test -s "$backup"

        docker compose exec -T db pg_restore \
            --list < "$backup" > /dev/null

        ls -lh "$backup"
    )

A successful archive listing does not replace a full
restore test. Discard incomplete backups if a command fails.

Backups contain sensitive application data and must
not be committed to Git.

Database cluster roles and deployment credentials
must be managed separately from database backups.

## Isolated Recovery Environment

Use a dedicated Compose project with an independent
network and PostgreSQL volume.

Only use a new, disposable recovery environment.

    docker compose -p homelab-inventory-restore \
        up -d --wait db

## Bootstrap Database Roles

    docker compose \
        -p homelab-inventory-restore \
        -f compose.yaml \
        -f compose.bootstrap.yaml \
        run --rm --build --no-deps bootstrap

## Restore the Backup

Set BACKUP to the absolute path of the selected archive.

    docker compose -p homelab-inventory-restore \
        exec -T db pg_restore \
        -U inventory_admin \
        -d homelab_inventory \
        --clean \
        --if-exists \
        --exit-on-error \
        --single-transaction \
        < "$BACKUP"

The clean option removes existing archive objects.
Never execute this command against the development
or production database during recovery testing.

## Invalidate Restored Sessions

Before allowing application access, invalidate
all restored authentication sessions.

    docker compose -p homelab-inventory-restore \
        exec -T db psql \
        -U inventory_admin \
        -d homelab_inventory \
        -v ON_ERROR_STOP=1 \
        -c "DELETE FROM inventory.auth_sessions;"

## Apply Pending Migrations

    docker compose \
        -p homelab-inventory-restore \
        -f compose.yaml \
        -f compose.migrate.yaml \
        run --rm --build --no-deps migrate \
        alembic -c app/alembic.ini upgrade head

## Verify Recovery

    docker compose -p homelab-inventory-restore \
        exec -T db psql \
        -U inventory_admin \
        -d homelab_inventory \
        -v ON_ERROR_STOP=1 \
        -c "SELECT version_num FROM inventory.alembic_version;" \
        -c "SELECT COUNT(*) FROM inventory.devices;" \
        -c "SELECT COUNT(*) FROM inventory.users;" \
        -c "SELECT COUNT(*) FROM inventory.auth_sessions;"

Also verify application connectivity using inventory_app
and validate INSERT, UPDATE and DELETE permissions
inside a rolled-back transaction.

## Recovery Test Results

Validation date: 2026-12-19.

- PostgreSQL custom-format backup: successful.
- Isolated database restoration: successful.
- Device and user recovery: successful.
- Authentication session invalidation: successful.
- Alembic schema upgrade: successful.
- Application database connectivity: successful.
- Application read and write permissions: successful.
- Transaction rollback: successful.
- Original development environment: operational.

## Cleanup

Remove only the disposable recovery environment.

    docker compose -p homelab-inventory-restore \
        down -v --remove-orphans

The backup archive remains on the host.

## Automated Backups

The backup script is located at scripts/backup.sh.

    ./scripts/backup.sh

Systemd unit templates are available in deploy/systemd/.

Install the service and timer:

    sudo install -m 644 deploy/systemd/homelab-inventory-backup@.service /etc/systemd/system/
    sudo install -m 644 deploy/systemd/homelab-inventory-backup@.timer /etc/systemd/system/
    sudo systemctl daemon-reload

Enable the daily backup timer:

    sudo systemctl enable --now homelab-inventory-backup@carlos.timer

Inspect execution logs:

    sudo journalctl -u homelab-inventory-backup@carlos.service

The service runs as the specified local user and
expects the repository under ~/proyectos/homelab-inventory.

### Backup Policy

- Daily execution at 03:00 local time.
- Persistent scheduling.
- Fourteen-day retention for automated backups.
- Manual backups excluded from automatic retention.
- Temporary file cleanup on script exit.
- Archive validation before retention.
- Backup files stored with permissions of 600.
- Execution results recorded in journald.

The service and retention policy were tested successfully
on 2026-12-19. The timer was enabled and its next
scheduled execution was verified.

## Pending Improvements

- Encrypted off-site backup storage.
- Automated recovery testing.
- Recovery monitoring and alerting.
- Definition of RPO and RTO targets.
