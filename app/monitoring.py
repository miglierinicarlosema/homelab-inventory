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

DEFAULT_HOST = "homelab-01"

HOST_SELECTORS = {
    "homelab-01": 'job="homelab-01"',
    "carlos-a520m-k-v2": 'job="carlos-a520m-k-v2"',
}


def queries_for_host(hostname: str) -> dict:
    if hostname not in HOST_SELECTORS:
        raise ValueError("Unknown monitoring host")

    selector = HOST_SELECTORS[hostname]

    return {
        "up": f'up{{{selector}}}',

        "cpu_percent":
            f'100 * (1 - avg(rate(node_cpu_seconds_total{{{selector},mode="idle"}}[5m])))',

        "memory_percent":
            f'100 * (1 - node_memory_MemAvailable_bytes{{{selector}}} / node_memory_MemTotal_bytes{{{selector}}})',

        "disk_percent":
            f'100 * (1 - node_filesystem_free_bytes{{{selector},mountpoint="/"}} / node_filesystem_size_bytes{{{selector},mountpoint="/"}})',

        "uptime_hours":
            f'(time() - node_boot_time_seconds{{{selector}}}) / 3600',
    }

SELECTOR = HOST_SELECTORS[DEFAULT_HOST]
QUERIES = queries_for_host(DEFAULT_HOST)


class MonitoringError(Exception):
    pass


def query_vector(query: str) -> list:
    connection = HTTPConnection(
        PROMETHEUS_HOST,
        PROMETHEUS_PORT,
        timeout=TIMEOUT,
    )

    try:
        params = urlencode({
            "query": query,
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

        if not isinstance(results, list):
            raise MonitoringError("Invalid vector result")

        return results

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


def sample_value(result: dict) -> float | None:
    try:
        value = float(result["value"][1])
    except (ValueError, TypeError, KeyError, IndexError,
            OverflowError) as exc:
        raise MonitoringError("Invalid metric value") from exc

    if not math.isfinite(value):
        return None

    return round(value, 2)


def scalar_value(results: list) -> float | None:
    if not results:
        return None

    if len(results) != 1:
        raise MonitoringError("Ambiguous metric result")

    return sample_value(results[0])


def query_metric(
    name: str,
    hostname: str = DEFAULT_HOST,
) -> float | None:
    queries = queries_for_host(hostname)
    return scalar_value(query_vector(queries[name]))


def get_host_metrics(
    hostname: str = DEFAULT_HOST,
) -> dict:
    queries = queries_for_host(hostname)
    availability = query_metric("up", hostname)

    result = {
        "hostname": hostname,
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
        for name in queries:
            if name != "up":
                result[name] = query_metric(name, hostname)

    return result


def get_all_host_metrics() -> list:
    return [
        get_host_metrics(hostname)
        for hostname in HOST_SELECTORS
    ]


CADVISOR_SELECTOR = (
    'job="cadvisor",instance="cadvisor:8080"'
)

MAX_CONTAINER_AGE = 180

CONTAINER_QUERIES = {
    "up": f'up{{{CADVISOR_SELECTOR}}}',

    "last_seen":
        f'time() - max by (name,id) ('
        f'container_last_seen{{{CADVISOR_SELECTOR},name!=""}})',

    "cpu_percent":
        f'100 * max by (name,id) (rate('
        f'container_cpu_usage_seconds_total'
        f'{{{CADVISOR_SELECTOR},name!="",cpu="total"}}[5m]))',

    "memory_mib":
        f'max by (name,id) ('
        f'container_memory_working_set_bytes'
        f'{{{CADVISOR_SELECTOR},name!=""}}) / 1024 / 1024',
}


def container_values(query: str) -> dict:
    values = {}

    for result in query_vector(query):
        try:
            labels = result["metric"]
            name = labels["name"]
            container_id = labels["id"]
        except (KeyError, TypeError) as exc:
            raise MonitoringError(
                "Invalid container labels"
            ) from exc

        if not isinstance(name, str) or not name:
            raise MonitoringError("Invalid container name")

        if not isinstance(container_id, str) or not container_id:
            raise MonitoringError("Invalid container ID")

        key = (name, container_id)

        if key in values:
            raise MonitoringError("Duplicate container metric")

        values[key] = sample_value(result)

    return values


def get_container_metrics() -> list:
    availability = scalar_value(
        query_vector(CONTAINER_QUERIES["up"])
    )

    if availability != 1:
        raise MonitoringError("cAdvisor unavailable")

    ages = container_values(CONTAINER_QUERIES["last_seen"])
    cpu = container_values(CONTAINER_QUERIES["cpu_percent"])
    memory = container_values(CONTAINER_QUERIES["memory_mib"])

    candidates = {}

    for key, age in ages.items():
        if age is None or not 0 <= age <= MAX_CONTAINER_AGE:
            continue

        name, _ = key

        candidates.setdefault(name, []).append((age, key))

    containers = []

    for name, entries in sorted(candidates.items()):
        entries.sort()

        age, key = entries[0]

        if len(entries) > 1 and entries[1][0] == age:
            raise MonitoringError("Ambiguous container name")

        containers.append({
            "name": name,
            "cpu_percent": cpu.get(key),
            "memory_mib": memory.get(key),
            "last_seen_seconds": age,
        })

    return containers
