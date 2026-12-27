# Infrastructure Alerting

Homelab Inventory integrates Prometheus alerting through
an authenticated, read-only API.

## Architecture

Node Exporter and cAdvisor provide infrastructure metrics.
Prometheus evaluates alerting rules independently of
the inventory application.

The FastAPI backend retrieves active and pending alerts
through the Prometheus HTTP API.

## Alerting rules

| Alert | Condition | Duration | Severity |
|---|---|---|---|
| HighCPUUsage | CPU > 85% | 5m | warning |
| HighMemoryUsage | Memory > 85% | 5m | warning |
| HighDiskUsage | Root filesystem usage > 90% | 5m | critical |
| HostExporterDown | Server exporter unavailable | 2m | critical |
| CadvisorDown | cAdvisor unavailable | 2m | critical |

Resource usage rules monitor both configured hosts.

Workstation shutdowns do not trigger the server exporter
availability alert.

## API

GET /api/v1/monitoring/alerts

Available to authenticated administrators and readers.

- HTTP 200: successful query or monitoring disabled.
- HTTP 401: authentication required.
- HTTP 503: monitoring service unavailable.

The client uses bounded responses, a network timeout
and selected alert fields.

## Dashboard

The dashboard displays:

- Active critical alerts.
- Active warning alerts.
- Pending alerts.
- A detailed table with severity, state and activation time.

Pending alerts are counted separately.

An empty alert list does not guarantee that every service
is healthy.

## Deployment

Prometheus rules are managed by the external monitoring
stack on the production server.

Configuration directory:

    ~/homelab/monitoring/rules/

Monitoring is disabled by default in local development.

## Limitations

- No external notifications are configured.
- The dashboard displays current alerts, not alert history.
- A complete server outage requires an independent observer.
- Alert evaluation does not require AI requests.

## Validation

The feature was validated using a temporary Prometheus
alert, followed by its removal and confirmation that
the dashboard returned to zero active alerts.

The application test suite passed 179 automated tests.
