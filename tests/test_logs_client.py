import json
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

import pytest

from app import logs


NOW = 1798390000000000000


@pytest.fixture
def loki(monkeypatch):
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200

    factory = Mock(return_value=connection)

    monkeypatch.setattr(logs, "HTTPConnection", factory)
    monkeypatch.setattr(logs.time, "time_ns", lambda: NOW)

    return factory, connection, response


def event(message, offset=1):
    return [
        str(NOW - offset * 1_000_000_000),
        message,
    ]


def payload(values):
    return json.dumps({
        "status": "success",
        "data": {
            "resultType": "streams",
            "result": [{
                "stream": {
                    "job": "homelab-inventory",
                    "syslog_app": "homelab-inventory-api",
                },
                "values": values,
            }],
        },
    }).encode()


def test_valid_log(loki):
    factory, connection, response = loki

    response.read.return_value = payload([
        event(
            "INFO: HOMELAB_HTTP method=GET "
            "route=/ready status=200 duration_ms=12"
        ),
    ])

    assert logs.get_logs() == [{
        "timestamp_ms": (NOW - 1_000_000_000) // 1_000_000,
        "severity": "info",
        "method": "GET",
        "route": "/ready",
        "status": 200,
        "duration_ms": 12,
    }]

    factory.assert_called_once_with(
        "loki-query", 8080, timeout=3
    )

    method, url = connection.request.call_args.args
    parsed = urlsplit(url)
    params = parse_qs(parsed.query)

    assert method == "GET"
    assert parsed.path == "/loki/api/v1/query_range"
    assert params["limit"] == ["100"]
    assert params["direction"] == ["backward"]
    assert params["end"] == [str(NOW)]
    assert params["start"] == [
        str(NOW - 900 * 1_000_000_000)
    ]

    connection.close.assert_called_once()


def test_privacy_filter(loki):
    _, _, response = loki

    response.read.return_value = payload([
        event("ERROR: fake-sensitive-value"),
        event(
            "INFO: HOMELAB_HTTP method=GET "
            "route=/ready?token=fake-secret "
            "status=200 duration_ms=20"
        ),
        event(
            "WARNING: HOMELAB_HTTP method=GET "
            "route=- status=404 duration_ms=2"
        ),
    ])

    result = logs.get_logs()

    assert len(result) == 1
    assert result[0]["status"] == 404
    assert "fake-secret" not in json.dumps(result)


@pytest.mark.parametrize("include_health, expected", [
    (False, 0),
    (True, 1),
])
def test_health_filter(loki, include_health, expected):
    _, _, response = loki

    response.read.return_value = payload([
        event(
            "INFO: HOMELAB_HTTP method=GET "
            "route=/health status=200 duration_ms=1"
        ),
    ])

    assert len(logs.get_logs(
        include_health=include_health
    )) == expected


def test_health_failure_preserved(loki):
    _, _, response = loki

    response.read.return_value = payload([
        event(
            "ERROR: HOMELAB_HTTP method=GET "
            "route=/health status=503 duration_ms=20"
        ),
    ])

    assert len(logs.get_logs()) == 1


def test_severity_filter(loki):
    _, _, response = loki

    response.read.return_value = payload([
        event(
            "INFO: HOMELAB_HTTP method=GET "
            "route=/ready status=200 duration_ms=10"
        ),
        event(
            "ERROR: HOMELAB_HTTP method=GET "
            "route=/ready status=503 duration_ms=15"
        ),
    ])

    result = logs.get_logs(severity="error")

    assert len(result) == 1
    assert result[0]["severity"] == "error"


def test_synthetic_log_excluded(loki):
    _, _, response = loki

    response.read.return_value = payload([
        event(
            "INFO: HOMELAB_HTTP method=GET "
            "route=/ready status=200 duration_ms=987654321"
        ),
    ])

    assert logs.get_logs() == []


def test_result_limit_and_order(loki):
    _, _, response = loki

    response.read.return_value = payload([
        event(
            "INFO: HOMELAB_HTTP method=GET "
            "route=/ready status=200 duration_ms=12",
            offset=i,
        )
        for i in range(150, 0, -1)
    ])

    result = logs.get_logs()

    assert len(result) == 100
    assert result[0]["timestamp_ms"] > result[-1]["timestamp_ms"]


def test_outside_period_excluded(loki):
    _, _, response = loki

    response.read.return_value = payload([
        event(
            "INFO: HOMELAB_HTTP method=GET "
            "route=/ready status=200 duration_ms=12",
            offset=3600,
        ),
    ])

    assert logs.get_logs(period="15m") == []


@pytest.mark.parametrize("body", [
    b"invalid json",
    b"{}",
    b'{"status":"error"}',
    b"x" * 131073,
])
def test_invalid_response(loki, body):
    _, connection, response = loki
    response.read.return_value = body

    with pytest.raises(logs.LogsError):
        logs.get_logs()

    connection.close.assert_called_once()


def test_http_error(loki):
    _, connection, response = loki
    response.status = 503

    with pytest.raises(logs.LogsError):
        logs.get_logs()

    connection.close.assert_called_once()


def test_timeout(loki):
    _, connection, _ = loki
    connection.request.side_effect = TimeoutError()

    with pytest.raises(logs.LogsError):
        logs.get_logs()

    connection.close.assert_called_once()
