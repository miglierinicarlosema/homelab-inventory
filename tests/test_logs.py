from unittest.mock import Mock

import pytest

from app import logs


ENDPOINT = "/api/v1/monitoring/logs"


def test_logs_require_auth(anonymous_client, monkeypatch):
    backend = Mock()

    monkeypatch.setattr(logs, "LOGS_ENABLED", True)
    monkeypatch.setattr(logs, "get_logs", backend)

    response = anonymous_client.get(ENDPOINT)

    assert response.status_code == 401
    backend.assert_not_called()


def test_logs_disabled(client, monkeypatch):
    backend = Mock()

    monkeypatch.setattr(logs, "LOGS_ENABLED", False)
    monkeypatch.setattr(logs, "get_logs", backend)

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json() == {
        "status": "disabled",
        "logs": [],
    }
    assert response.headers["Cache-Control"] == "no-store"

    backend.assert_not_called()


@pytest.mark.parametrize("fixture", ["client", "reader_client"])
def test_logs_available(request, fixture, monkeypatch):
    client = request.getfixturevalue(fixture)

    events = [{
        "timestamp_ms": 1798390000000,
        "severity": "info",
        "method": "GET",
        "route": "/ready",
        "status": 200,
        "duration_ms": 12,
    }]

    backend = Mock(return_value=events)

    monkeypatch.setattr(logs, "LOGS_ENABLED", True)
    monkeypatch.setattr(logs, "get_logs", backend)

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "logs": events,
    }
    assert response.headers["Cache-Control"] == "no-store"

    backend.assert_called_once_with(
        period="15m",
        severity="all",
        include_health=False,
    )


@pytest.mark.parametrize("params", [
    {"period": "30d"},
    {"severity": "invalid"},
    {"include_health": "invalid"},
])
def test_invalid_filters(client, monkeypatch, params):
    backend = Mock()

    monkeypatch.setattr(logs, "LOGS_ENABLED", True)
    monkeypatch.setattr(logs, "get_logs", backend)

    response = client.get(ENDPOINT, params=params)

    assert response.status_code == 422
    backend.assert_not_called()


def test_logs_unavailable(client, monkeypatch):
    monkeypatch.setattr(logs, "LOGS_ENABLED", True)
    monkeypatch.setattr(
        logs,
        "get_logs",
        Mock(side_effect=logs.LogsError("Connection failed")),
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json()["detail"] == "Log service unavailable"


def test_unknown_route_hidden(client, monkeypatch):
    monkeypatch.setattr(logs, "LOGS_ENABLED", True)
    monkeypatch.setattr(
        logs,
        "get_logs",
        Mock(return_value=[{
            "timestamp_ms": 1798390000000,
            "severity": "warning",
            "method": "GET",
            "route": "/private-value",
            "status": 404,
            "duration_ms": 2,
        }]),
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json()["logs"][0]["route"] == "-"


@pytest.mark.parametrize("route, expected", [
    ("/api/v1/monitoring/logs", "/api/v1/monitoring/logs"),
    ("/api/v1/devices/{device_id}", "/api/v1/devices/{device_id}"),
    ("/api/v1/devices/12345", "-"),
])
def test_included_router_paths(client, monkeypatch, route, expected):
    monkeypatch.setattr(logs, "LOGS_ENABLED", True)
    monkeypatch.setattr(
        logs,
        "get_logs",
        Mock(return_value=[{
            "timestamp_ms": 1798390000000,
            "severity": "info",
            "method": "GET",
            "route": route,
            "status": 200,
            "duration_ms": 15,
        }]),
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json()["logs"][0]["route"] == expected
