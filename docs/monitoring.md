# Infrastructure Monitoring

## Architecture

Homelab Inventory retrieves infrastructure metrics
from an existing Prometheus instance.

The application and Prometheus communicate through
an internal Docker bridge network named
homelab-observability.

PostgreSQL remains attached to the inventory network.

## Metrics

- Node Exporter scrape availability.
- CPU utilization over a five-minute window.
- Memory utilization.
- Root filesystem utilization.
- System uptime.

The monitoring endpoint requires authentication
and supports administrator and reader roles.

## API

GET /api/v1/monitoring/hosts

Monitoring is disabled by default in development.

The API returns HTTP 503 when Prometheus queries fail.
Inventory operations remain independent of monitoring.

## Production Deployment

Create the shared network if it does not exist:

    sudo docker network create \
        --driver bridge \
        --internal \
        homelab-observability

Attach Prometheus to this network while preserving
its existing network and persistent storage.

Deploy the inventory API with both Compose files:

    sudo docker compose \
        -f compose.yaml \
        -f compose.monitoring.yaml \
        up -d --build --wait --no-deps api

Production deployments must include the monitoring
configuration to preserve the shared network.

## Deployment Permissions

Application containers run as non-root users.

Use umask 022 when checking out application source
files, while maintaining restrictive permissions
for credentials and backups.

Application source files must be readable by
the unprivileged container user.

## Validation

Validated on 2026-12-19:

- 105 automated tests passed in development.
- Docker network connectivity verified.
- Existing Prometheus volume preserved.
- Prometheus targets operational.
- Live infrastructure metrics retrieved.
- HTTPS dashboard verified.
- Anonymous monitoring access rejected.
- Database readiness verified.

## Future Improvements

- Multiple monitored hosts.
- Container resource monitoring.
- Historical metric visualization.
- Alert integration.
- LLM-assisted infrastructure diagnostics.

## Docker Container Monitoring

Container metrics are retrieved from cAdvisor
through Prometheus.

GET /api/v1/monitoring/containers

The endpoint provides CPU utilization, memory working
set and metric freshness for each monitored container.

Container identity is used to avoid mixing metrics
from recreated instances.

When multiple instances share a name, the freshest
valid observation is selected. Equal-age ambiguity
returns a controlled error.

Production validation:

- Eight Docker containers monitored.
- Container recreation incident reproduced and fixed.
- Regression tests added.
- 118 automated tests passed.
- Dashboard validated through HTTPS.
