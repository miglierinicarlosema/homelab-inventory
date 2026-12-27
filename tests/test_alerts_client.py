import json

import pytest
from unittest.mock import Mock

from app import alerts, monitoring


@pytest.fixture
def prometheus(monkeypatch):
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200

    factory = Mock(return_value=connection)
    monkeypatch.setattr(alerts, "HTTPConnection", factory)

    return factory, connection, response


def payload(items):
    return json.dumps({
        "status": "success",
        "data": {"alerts": items},
    }).encode()


def sample_alert(state="firing"):
    return {
        "labels": {
            "alertname": "HighMemoryUsage",
            "severity": "warning",
            "job": "homelab-01",
            "instance": "192.168.0.241:9100",
        },
        "annotations": {
            "summary": "Consumo elevado de memoria",
        },
        "state": state,
        "activeAt": "2026-12-27T16:55:19Z",
        "value": "90.5",
    }


@pytest.mark.parametrize("state", ["firing", "pending"])
def test_valid_alert(prometheus, state):
    factory, connection, response = prometheus
    response.read.return_value = payload([
        sample_alert(state)
    ])

    assert alerts.get_alerts() == [{
        "name": "HighMemoryUsage",
        "severity": "warning",
        "job": "homelab-01",
        "summary": "Consumo elevado de memoria",
        "state": state,
        "active_at": "2026-12-27T16:55:19Z",
    }]

    factory.assert_called_once_with(
        "prometheus", 9090, timeout=2
    )

    connection.request.assert_called_once_with(
        "GET", "/api/v1/alerts"
    )

    connection.close.assert_called_once()


def test_empty_alerts(prometheus):
    _, connection, response = prometheus
    response.read.return_value = payload([])

    assert alerts.get_alerts() == []
    connection.close.assert_called_once()


@pytest.mark.parametrize("body", [
    b"invalid json",
    b"{}",
    b'{"status": "error"}',
    payload([{}]),
    payload([sample_alert("invalid")]),
    payload([sample_alert()] * 101),
    b"x" * 65537,
])
def test_invalid_response(prometheus, body):
    _, connection, response = prometheus
    response.read.return_value = body

    with pytest.raises(monitoring.MonitoringError):
        alerts.get_alerts()

    connection.close.assert_called_once()


def test_http_error(prometheus):
    _, connection, response = prometheus
    response.status = 503

    with pytest.raises(monitoring.MonitoringError):
        alerts.get_alerts()

    connection.close.assert_called_once()


def test_timeout(prometheus):
    _, connection, _ = prometheus
    connection.request.side_effect = TimeoutError()

    with pytest.raises(monitoring.MonitoringError):
        alerts.get_alerts()

    connection.close.assert_called_once()
