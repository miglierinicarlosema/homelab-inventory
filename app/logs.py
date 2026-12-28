import json
import os
import re
import time

from http.client import HTTPConnection, HTTPException
from urllib.parse import urlencode


LOGS_ENABLED = (
    os.environ.get("LOGS_ENABLED", "false").lower() == "true"
)

LOKI_HOST = "loki-query"
LOKI_PORT = 8080

MAX_RESULTS = 100
MAX_RESPONSE_BYTES = 131072
TIMEOUT_SECONDS = 3

PERIODS = {
    "15m": 900,
    "1h": 3600,
    "6h": 21600,
}

SEVERITIES = {
    "all": None,
    "info": "INFO",
    "warning": "WARNING",
    "error": "ERROR",
}

LOG_PATTERN = re.compile(
    r"(INFO|WARNING|ERROR): +HOMELAB_HTTP "
    r"method=(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS|OTHER) "
    r"route=(-|/[A-Za-z0-9_./{}-]{0,120}) "
    r"status=([1-5][0-9]{2}) "
    r"duration_ms=([0-9]{1,12})"
)


class LogsError(Exception):
    pass


def build_query(severity="all", include_health=False):
    level = SEVERITIES[severity]

    query = (
        '{job="homelab-inventory",'
        'syslog_app="homelab-inventory-api"}'
        ' |= "HOMELAB_HTTP"'
        ' !~ "duration_ms=987654321$"'
    )

    if level:
        query += f' |~ "^{level}:"'

    if not include_health:
        query += ' != "route=/health status=200 "'

    return query


def get_logs(period="15m", severity="all", include_health=False):
    end = time.time_ns()
    start = end - PERIODS[period] * 1_000_000_000

    params = urlencode({
        "query": build_query(severity, include_health),
        "start": str(start),
        "end": str(end),
        "limit": MAX_RESULTS,
        "direction": "backward",
    })

    conn = HTTPConnection(
        LOKI_HOST,
        LOKI_PORT,
        timeout=TIMEOUT_SECONDS,
    )

    try:
        conn.request("GET", f"/loki/api/v1/query_range?{params}")
        response = conn.getresponse()

        if response.status != 200:
            raise LogsError("Log service unavailable")

        raw = response.read(MAX_RESPONSE_BYTES + 1)

        if len(raw) > MAX_RESPONSE_BYTES:
            raise LogsError("Log response too large")

        payload = json.loads(raw)

        if payload["status"] != "success":
            raise LogsError("Invalid log response")

        data = payload["data"]

        if data["resultType"] != "streams":
            raise LogsError("Invalid log response")

        events = []

        for stream in data["result"]:
            for timestamp, message in stream["values"]:
                match = LOG_PATTERN.fullmatch(message)

                if not match:
                    continue

                level, method, route, status, duration = match.groups()

                timestamp_ns = int(timestamp)
                status = int(status)
                duration = int(duration)

                if not start <= timestamp_ns < end:
                    continue

                if duration == 987654321:
                    continue

                if severity != "all" and level != SEVERITIES[severity]:
                    continue

                if not include_health and route == "/health" and status == 200:
                    continue

                events.append({
                    "timestamp_ms": timestamp_ns // 1_000_000,
                    "severity": level.lower(),
                    "method": method,
                    "route": route,
                    "status": status,
                    "duration_ms": duration,
                })

        events.sort(
            key=lambda event: event["timestamp_ms"],
            reverse=True,
        )

        return events[:MAX_RESULTS]

    except (
        OSError, HTTPException, ValueError, TypeError,
        KeyError, IndexError, AttributeError, RecursionError,
    ):
        raise LogsError("Log service unavailable") from None

    finally:
        conn.close()
