import json
import math
import os

from http.client import HTTPConnection, HTTPException
from urllib.parse import urlencode


MONITORING_ENABLED = (
    os.environ.get("MONITORING_ENABLED", "false").lower()
    == "true"
)

PROMETHEUS_HOST = "prometheus"
PROMETHEUS_PORT = 9090
TIMEOUT = 2
MAX_RESPONSE_BYTES = 65536

SELECTOR = 'job="homelab-01"'

QUERIES = {
    "up": f'up{{{SELECTOR}}}',

    "cpu_percent":
        f'100 * (1 - avg(rate(node_cpu_seconds_total{{{SELECTOR},mode="idle"}}[5m])))',

    "memory_percent":
        f'100 * (1 - node_memory_MemAvailable_bytes{{{SELECTOR}}} / node_memory_MemTotal_bytes{{{SELECTOR}}})',

    "disk_percent":
        f'100 * (1 - node_filesystem_free_bytes{{{SELECTOR},mountpoint="/"}} / node_filesystem_size_bytes{{{SELECTOR},mountpoint="/"}})',

    "uptime_hours":
        f'(time() - node_boot_time_seconds{{{SELECTOR}}}) / 3600',
}


class MonitoringError(Exception):
    pass


def query_metric(name: str) -> float | None:
    connection = HTTPConnection(
        PROMETHEUS_HOST,
        PROMETHEUS_PORT,
        timeout=TIMEOUT,
    )

    try:
        params = urlencode({
            "query": QUERIES[name],
            "timeout": "1s",
        })

        connection.request(
            "GET",
            f"/api/v1/query?{params}",
        )

        response = connection.getresponse()

        if response.status != 200:
            raise MonitoringError("Prometheus query failed")

        raw = response.read(MAX_RESPONSE_BYTES + 1)

        if len(raw) > MAX_RESPONSE_BYTES:
            raise MonitoringError("Response too large")

        payload = json.loads(raw)

        if payload["status"] != "success":
            raise MonitoringError("Prometheus query unsuccessful")

        data = payload["data"]

        if data["resultType"] != "vector":
            raise MonitoringError("Unexpected result type")

        results = data["result"]

        if not results:
            return None

        if len(results) != 1:
            raise MonitoringError("Ambiguous metric result")

        value = float(results[0]["value"][1])

        if not math.isfinite(value):
            return None

        return round(value, 2)

    except (
        OSError,
        HTTPException,
        ValueError,
        KeyError,
        TypeError,
        IndexError,
    ) as exc:
        raise MonitoringError(
            "Monitoring service unavailable"
        ) from exc

    finally:
        connection.close()


def get_host_metrics() -> dict:
    availability = query_metric("up")

    result = {
        "hostname": "homelab-01",
        "status": (
            "online" if availability == 1
            else "offline" if availability == 0
            else "unknown"
        ),
        "cpu_percent": None,
        "memory_percent": None,
        "disk_percent": None,
        "uptime_hours": None,
    }

    if availability == 1:
        for name in QUERIES:
            if name != "up":
                result[name] = query_metric(name)

    return result
