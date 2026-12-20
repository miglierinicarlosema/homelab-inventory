import json
import math
import time

from http.client import HTTPConnection, HTTPException
from urllib.parse import urlencode

from app import monitoring


PERIODS = {
    "1h": (3600, 60),
    "6h": (21600, 180),
    "24h": (86400, 600),
    "7d": (604800, 3600),
}

METRICS = (
    "cpu_percent",
    "memory_percent",
    "disk_percent",
)

MAX_POINTS = 169


def query_range(
    metric, start, end, step,
    hostname=monitoring.DEFAULT_HOST,
):
    queries = monitoring.queries_for_host(hostname)
    selector = monitoring.HOST_SELECTORS[hostname]
    query = (
        f'({queries[metric]}) '
        f'and on() (up{{{selector}}} == 1)'
    )

    params = urlencode({
        "query": query,
        "start": start,
        "end": end,
        "step": step,
        "timeout": "1s",
    })

    connection = HTTPConnection(
        monitoring.PROMETHEUS_HOST,
        monitoring.PROMETHEUS_PORT,
        timeout=monitoring.TIMEOUT,
    )

    try:
        connection.request(
            "GET",
            f"/api/v1/query_range?{params}",
        )

        response = connection.getresponse()

        if response.status != 200:
            raise monitoring.MonitoringError(
                "Historical query failed"
            )

        raw = response.read(
            monitoring.MAX_RESPONSE_BYTES + 1
        )

        if len(raw) > monitoring.MAX_RESPONSE_BYTES:
            raise monitoring.MonitoringError(
                "Historical response too large"
            )

        payload = json.loads(raw)

        if payload["status"] != "success":
            raise monitoring.MonitoringError(
                "Historical query unsuccessful"
            )

        data = payload["data"]

        if data["resultType"] != "matrix":
            raise monitoring.MonitoringError(
                "Unexpected result type"
            )

        results = data["result"]

        if not isinstance(results, list):
            raise monitoring.MonitoringError(
                "Invalid matrix result"
            )

        if not results:
            return []

        if len(results) != 1:
            raise monitoring.MonitoringError(
                "Ambiguous historical result"
            )

        values = results[0]["values"]

        if (
            not isinstance(values, list)
            or len(values) > MAX_POINTS
        ):
            raise monitoring.MonitoringError(
                "Invalid historical samples"
            )

        return values

    except (
        OSError,
        HTTPException,
        ValueError,
        TypeError,
        KeyError,
        IndexError,
    ) as exc:
        raise monitoring.MonitoringError(
            "Historical monitoring unavailable"
        ) from exc

    finally:
        connection.close()


def build_series(samples, start, end, step):
    timestamps = list(range(start, end + 1, step))
    points = dict.fromkeys(timestamps)
    seen = set()

    try:
        for sample in samples:
            timestamp, raw_value = sample

            if timestamp not in points or timestamp in seen:
                raise monitoring.MonitoringError(
                    "Invalid historical timestamp"
                )

            seen.add(timestamp)

            value = float(raw_value)

            if math.isfinite(value) and 0 <= value <= 100:
                points[timestamp] = round(value, 2)

    except (
        ValueError,
        TypeError,
        OverflowError,
    ) as exc:
        raise monitoring.MonitoringError(
            "Invalid historical metric"
        ) from exc

    valid = [
        value for value in points.values()
        if value is not None
    ]

    return {
        "points": [
            {
                "timestamp": timestamp,
                "value": value,
            }
            for timestamp, value in points.items()
        ],
        "statistics": {
            "min": min(valid) if valid else None,
            "max": max(valid) if valid else None,
            "avg": (
                round(sum(valid) / len(valid), 2)
                if valid else None
            ),
            "samples": len(valid),
        },
    }


def get_history(period, hostname=monitoring.DEFAULT_HOST):
    monitoring.queries_for_host(hostname)
    duration, step = PERIODS[period]

    end = int(time.time()) // 60 * 60
    start = end - duration

    series = {}

    for metric in METRICS:
        samples = query_range(
            metric, start, end, step, hostname
        )

        series[metric] = build_series(
            samples, start, end, step
        )

    return {
        "status": "ok",
        "hostname": hostname,
        "period": period,
        "start": start,
        "end": end,
        "step_seconds": step,
        "series": series,
    }
