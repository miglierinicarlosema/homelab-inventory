# Centralized Application Logging

## Architecture

FastAPI -> Docker Syslog -> Grafana Alloy -> Loki -> Grafana

## Components

- Grafana Loki 3.7.0
- Grafana Alloy 1.23.0
- Docker Syslog logging driver
- FastAPI request logging middleware

## Privacy and Security

- Sanitized HTTP request events.
- HTTP methods, route templates, status codes and duration.
- No raw URLs, query parameters, cookies or request bodies.
- No client IP addresses or authorization headers in sanitized events.
- Application tag and content filtering in Alloy.
- Non-root Alloy container.
- Linux capabilities removed.
- No Docker socket access.
- Localhost-only Syslog port.
- Dedicated internal Loki network.
- Alloy usage statistics disabled.

## Storage and Limitations

- Loki retention configured for 72 hours.
- Bounded local Docker logging cache.
- UDP transport and non-blocking logging may lose messages.
- Logging is intended for observability, not guaranteed auditing.
- Application tag filtering is not sender authentication.
- Raw exceptions may remain in the local Docker cache.
- Centralized filtering is not a general-purpose secret detector.

## Optional Deployment

A configured local Alloy collector is required.

    docker compose \
        -f compose.yaml \
        -f compose.monitoring.yaml \
        -f compose.assistant.yaml \
        -f compose.logging.yaml \
        up -d --build --wait --no-deps api

Omit the logging overlay during regular local development.

Collector infrastructure is managed separately.

## LogQL Examples

All HTTP events:

    {job="homelab-inventory"} |= "HOMELAB_HTTP"

HTTP server errors:

    {job="homelab-inventory"} |= "HOMELAB_HTTP" |~ "status=5[0-9]{2}"

## Validation

- Application tag filtering verified.
- Log content filtering verified.
- Docker Syslog forwarding verified.
- Local logging cache verified.
- Request log privacy tested.
- HTTP 404 and 500 logging tested.
- 182 passing automated tests.

Production application deployment is verified separately.
