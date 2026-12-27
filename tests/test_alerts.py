import pytest

from unittest.mock import Mock
from app import alerts, monitoring


ENDPOINT = "/api/v1/monitoring/alerts"


def test_alerts_require_auth(anonymous_client, monkeypatch):
    backend = Mock()
    monkeypatch.setattr(alerts, "get_alerts", backend)
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )

    response = anonymous_client.get(ENDPOINT)

    assert response.status_code == 401
    backend.assert_not_called()


def test_alerts_disabled(client, monkeypatch):
    backend = Mock()
    monkeypatch.setattr(alerts, "get_alerts", backend)
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", False
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json() == {
        "status": "disabled",
        "alerts": [],
    }

    backend.assert_not_called()


@pytest.mark.parametrize("fixture", ["client", "reader_client"])
def test_alerts_available(request, fixture, monkeypatch):
    client = request.getfixturevalue(fixture)

    items = [{
        "name": "HighMemoryUsage",
        "severity": "warning",
        "job": "homelab-01",
        "state": "firing",
        "summary": "Consumo elevado de memoria",
        "active_at": "2026-12-27T16:55:19Z",
    }]

    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )
    monkeypatch.setattr(
        alerts, "get_alerts", lambda: items
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "alerts": items,
    }


def test_alerts_unavailable(client, monkeypatch):
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )
    monkeypatch.setattr(
        alerts,
        "get_alerts",
        Mock(side_effect=monitoring.MonitoringError(
            "Connection failed"
        )),
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 503
    assert response.headers["Cache-Control"] == "no-store"
    assert client.get("/ready").status_code == 200
