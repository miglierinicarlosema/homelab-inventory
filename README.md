# Homelab Inventory

[![Integration Tests](https://github.com/miglierinicarlosema/homelab-inventory/actions/workflows/ci.yaml/badge.svg)](https://github.com/miglierinicarlosema/homelab-inventory/actions/workflows/ci.yaml)

A self-hosted infrastructure inventory and monitoring platform
designed for homelab environments.

## Features

- REST API for infrastructure inventory.
- Device creation, retrieval, update and deletion.
- Responsive web dashboard.
- Session-based authentication.
- Argon2id password hashing.
- Administrator and reader roles.
- CSRF protection and login rate limiting.
- Absolute and idle session expiration.
- Configurable HTTPS session cookies.
- Non-root application containers.
- Verified PostgreSQL backup and recovery.
- PostgreSQL database with integrity constraints.
- Automated database bootstrap.
- Database schema migrations with Alembic.
- Role-based database permissions.
- Docker Compose secret management.
- Isolated integration testing environment.
- Continuous integration with GitHub Actions.

## Technology Stack

| Component | Technology |
|-----------|------------|
| Language | Python 3.12 |
| Backend | FastAPI |
| Database | PostgreSQL 17 |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Validation | Pydantic |
| Frontend | HTML, CSS, JavaScript |
| Containers | Docker |
| Orchestration | Docker Compose |
| Testing | pytest, HTTPX2 |
| CI | GitHub Actions |

## Architecture

```mermaid
flowchart TD
    Browser[Web Browser] --> API[FastAPI]
    API --> ORM[SQLAlchemy]
    ORM --> DB[(PostgreSQL)]
    Bootstrap[Database Bootstrap] --> DB
    Migration[Alembic] --> DB
    GitHub[GitHub Actions] --> Tests[Pytest]
    Tests --> TestDB[(Isolated PostgreSQL)]
```

## Database Security

The application uses three separate database roles:

| Role | Responsibility |
|------|----------------|
| inventory_admin | Database administration and bootstrap |
| inventory_migrator | Schema ownership and migrations |
| inventory_app | Application data access |

The application role cannot create tables or modify
Alembic migration metadata.

Sensitive configuration files are excluded from Git
and the Docker build context.

## Getting Started

### Prerequisites

- Git
- Docker Engine
- Docker Compose v2
- OpenSSL

### Clone the repository

```bash
git clone git@github.com:miglierinicarlosema/homelab-inventory.git
cd homelab-inventory
```

### Initialize local credentials

Run the following only for a fresh installation.
Do not overwrite existing credentials.

```bash
(
    set -e
    set -o noclobber
    umask 077

    mkdir -p secrets
    chmod 700 secrets

    printf 'POSTGRES_DB=homelab_inventory\nPOSTGRES_USER=inventory_admin\nPOSTGRES_PASSWORD=%s\n' \
        "$(openssl rand -hex 32)" > .env

    printf '%s' "$(openssl rand -hex 32)" \
        > secrets/inventory_app_password

    printf '%s' "$(openssl rand -hex 32)" \
        > secrets/inventory_migrator_password
)
```

### Configure container user

Application, bootstrap, migration and testing containers
run as a non-root user.

Set the following variables before building:

    export APP_UID="$(id -u)"
    export APP_GID="$(id -g)"

The default UID and GID are 1000.

Secret files retain permissions of 600.

GitHub Actions automatically configures the user
identifiers for its execution environment.

The API healthcheck uses /health, while /ready
verifies database connectivity.

### Start PostgreSQL

```bash
docker compose up -d --wait db
```

### Bootstrap database roles and permissions

```bash
docker compose \
  -f compose.yaml \
  -f compose.bootstrap.yaml \
  run --rm --build --no-deps bootstrap
```

### Apply database migrations

```bash
docker compose \
  -f compose.yaml \
  -f compose.migrate.yaml \
  run --rm --build --no-deps migrate \
  alembic -c app/alembic.ini upgrade head
```

### Start the application

```bash
docker compose up -d --build api
```

### Create the initial administrator

    docker compose run --rm --no-deps api python -m app.create_user carlos --role admin

The command prompts interactively for a password.

Open http://localhost:8000/ui/ and sign in.

### Clean up expired sessions

    docker compose run --rm --no-deps api python -m app.cleanup_sessions

## Access

| Resource | URL |
|----------|-----|
| Web dashboard | http://localhost:8000/ui/ |
| Swagger documentation | http://localhost:8000/docs |
| OpenAPI schema | http://localhost:8000/openapi.json |
| Health endpoint | http://localhost:8000/health |
| Readiness endpoint | http://localhost:8000/ready |

The application binds to localhost by default.

Inventory endpoints require an authenticated session.
Administrators can manage devices, while readers
have read-only access.

Passwords are hashed using Argon2id.
Authenticated write operations require CSRF protection.
Sessions expire after one hour or 15 minutes of inactivity.

HTTPS session cookies are enabled when APP_ORIGIN
is configured with an HTTPS origin.

HTTPS termination must be configured separately.

Do not expose it directly to untrusted networks.

## REST API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /health | Application liveness |
| GET | /ready | Database readiness |
| GET | /api/v1/devices | List devices |
| POST | /api/v1/devices | Register device |
| GET | /api/v1/devices/{id} | Retrieve device |
| PATCH | /api/v1/devices/{id} | Update device |
| DELETE | /api/v1/devices/{id} | Delete device |

## Testing

Tests run against a separate PostgreSQL container,
network and volume.

They cover:

- Application health and database readiness.
- Device CRUD operations.
- Hostname normalization and uniqueness.
- Invalid input rejection.
- BIGINT identifier boundaries.
- Database integrity constraints.
- Application database role verification.

The automated test suite contains 206 tests, including:

- Authentication and authorization.
- Password hashing and verification.
- Session creation, expiration and revocation.
- CSRF protection.
- Login rate limiting.
- Secure cookie configuration.
- Expired session cleanup.

The complete automated setup is defined in:

.github/workflows/ci.yaml

GitHub Actions provisions PostgreSQL, generates temporary
credentials, bootstraps roles, applies migrations and
executes the integration tests.

## Backup and Disaster Recovery

Manual PostgreSQL backup and isolated recovery
have been successfully validated.

See [Backup and Recovery](docs/backup-recovery.md)
for the complete recovery procedure.

## Infrastructure Monitoring

Homelab Inventory integrates with Prometheus
to display live infrastructure metrics.

See [Monitoring Documentation](docs/monitoring.md)
for architecture and deployment instructions.

## Infrastructure Alerting

See [Alerting Documentation](docs/alerts.md).

## Centralized Logging

Sanitized HTTP request logging with optional Docker Syslog,
Grafana Alloy and Loki integration.

See [Logging Documentation](docs/logging.md).

See [Application Log Explorer](docs/logs-explorer.md).

## Project Structure

```text
homelab-inventory/
├── .github/workflows/
├── app/
│   ├── migrations/
│   ├── models/
│   ├── routers/
│   ├── schemas/
│   ├── static/
│   ├── bootstrap.py
│   ├── database.py
│   └── main.py
├── docs/
├── tests/
├── compose.yaml
├── compose.bootstrap.yaml
├── compose.migrate.yaml
├── compose.test.yaml
├── Dockerfile
├── Dockerfile.test
├── requirements.txt
├── requirements-test.txt
└── README.md
```

## Roadmap

- [x] FastAPI REST backend
- [x] PostgreSQL database
- [x] Database security and role separation
- [x] Automated database bootstrap
- [x] Alembic migrations
- [x] Device CRUD API
- [x] Initial web dashboard
- [x] Integration test suite
- [x] GitHub Actions CI
- [x] Web-based device management
- [x] Application authentication and authorization
- [x] Authentication hardening
- [x] Non-root application containers
- [x] Session expiration and cleanup
- [x] Manual backup and recovery validation
- [x] Protected homelab deployment
- [x] Prometheus integration
- [x] Initial infrastructure monitoring
- [x] Multi-host and historical monitoring
- [x] Scheduled local backups and retention
- [ ] Automated recovery testing and off-site backups
- [ ] Ansible integration
- [ ] Continuous delivery
- [x] LLM-powered infrastructure assistant
- [x] Prometheus infrastructure alerts
- [x] Loki and Grafana Alloy logging pipeline (validated)
- [ ] In-application log explorer
- [ ] Read-only MCP server

## Author

Carlos Emanuel Miglierini

Personal project focused on software engineering,
Linux system administration, DevOps and observability.

## Project Status

Active development — version 0.1.0
