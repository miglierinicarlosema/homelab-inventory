import json

from http.client import HTTPConnection, HTTPException

from app import monitoring


MAX_ALERTS = 100


def normalize_alert(alert):
    labels = alert["labels"]
    annotations = alert.get("annotations", {})

    name = labels["alertname"]
    severity = labels.get("severity", "unknown")
    job = labels.get("job", "")
    state = alert["state"]
    summary = annotations.get("summary", "")
    active_at = alert["activeAt"]

    fields = {
        "name": (name, 128),
        "severity": (severity, 32),
        "job": (job, 128),
        "state": (state, 32),
        "summary": (summary, 512),
        "active_at": (active_at, 80),
    }

    for value, limit in fields.values():
        if not isinstance(value, str) or len(value) > limit:
            raise monitoring.MonitoringError(
                "Invalid alert field"
            )

    if not name or not active_at:
        raise monitoring.MonitoringError(
            "Missing alert information"
        )

    if state not in ("pending", "firing"):
        raise monitoring.MonitoringError(
            "Invalid alert state"
        )

    if severity not in ("critical", "warning", "info"):
        severity = "unknown"

    return {
        "name": name,
        "severity": severity,
        "job": job,
        "state": state,
        "summary": summary,
        "active_at": active_at,
    }


def get_alerts():
    connection = HTTPConnection(
        monitoring.PROMETHEUS_HOST,
        monitoring.PROMETHEUS_PORT,
        timeout=monitoring.TIMEOUT,
    )

    try:
        connection.request("GET", "/api/v1/alerts")
        response = connection.getresponse()

        if response.status != 200:
            raise monitoring.MonitoringError(
                "Alert query failed"
            )

        raw = response.read(
            monitoring.MAX_RESPONSE_BYTES + 1
        )

        if len(raw) > monitoring.MAX_RESPONSE_BYTES:
            raise monitoring.MonitoringError(
                "Alert response too large"
            )

        payload = json.loads(raw)

        if payload["status"] != "success":
            raise monitoring.MonitoringError(
                "Alert query unsuccessful"
            )

        alerts = payload["data"]["alerts"]

        if (
            not isinstance(alerts, list)
            or len(alerts) > MAX_ALERTS
        ):
            raise monitoring.MonitoringError(
                "Invalid alert list"
            )

        return [
            normalize_alert(alert)
            for alert in alerts
        ]

    except (
        OSError,
        HTTPException,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        RecursionError,
    ) as exc:
        raise monitoring.MonitoringError(
            "Alert monitoring unavailable"
        ) from exc

    finally:
        connection.close()
