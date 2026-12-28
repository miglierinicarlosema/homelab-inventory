# Application Log Explorer

## Overview

The dashboard provides authenticated, read-only access
to sanitized HTTP request logs stored in Grafana Loki.

## Architecture

    Browser -> FastAPI -> NGINX query proxy -> Loki

    FastAPI -> Docker Syslog -> Alloy -> Loki

The application uses a dedicated internal Docker network
to query Loki through a restricted reverse proxy.

## Features

- Authenticated access for administrators and readers.
- Time ranges of 15 minutes, 1 hour and 6 hours.
- Severity filtering.
- HTTP methods, route templates and response codes.
- Request latency in milliseconds.
- Successful healthcheck filtering.
- Optional automatic refresh every 30 seconds.
- Maximum of 100 records per query.

## Security

- Logging queries are disabled by default.
- No arbitrary LogQL input through the application.
- Restricted HTTP methods and paths at the proxy.
- No published proxy ports.
- Bounded response size and network timeouts.
- Unknown application routes are hidden.
- Raw log messages are not returned to the browser.
- DOM rendering uses textContent.
- Responses use Cache-Control: no-store.

The proxy is not an independent authentication layer.
Only trusted services should join its query network.

## Deployment

Use compose.logs-query.yaml in addition to the
required application Compose files.

The external homelab-logs-query network and the
loki-query service must be provisioned separately.

Omit this overlay during regular local development.

## API

    GET /api/v1/monitoring/logs

Supported parameters:

- period: 15m, 1h, 6h
- severity: all, info, warning, error
- include_health: true or false

Dashboard counters describe the returned records,
not the total number of events stored in Loki.

## Validation

- 27 additional automated backend tests.
- Authentication and authorization verified.
- Invalid filters rejected.
- Response limits and log filtering verified.
- Internal proxy queries verified.
- Unsupported proxy operations rejected.
- Local dashboard integration verified in disabled mode.

Production dashboard retrieval verified with real Loki records.
Route-template regression tests cover documented router paths.
