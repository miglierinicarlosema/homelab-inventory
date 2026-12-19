import pytest

from app import monitoring


ENDPOINT = "/api/v1/monitoring/hosts"


def test_monitoring_requires_auth(anonymous_client):
    response = anonymous_client.get(ENDPOINT)
    assert response.status_code == 401


def test_monitoring_disabled(client, monkeypatch):
    monkeypatch.setattr(monitoring, "MONITORING_ENABLED", False)

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json() == {
        "status": "disabled",
        "hosts": [],
    }


@pytest.mark.parametrize("fixture", ["client", "reader_client"])
def test_monitoring_online(request, fixture, monkeypatch):
    client = request.getfixturevalue(fixture)

    monkeypatch.setattr(monitoring, "MONITORING_ENABLED", True)

    metrics = {
        "up": 1,
        "cpu_percent": 13.83,
        "memory_percent": 36.25,
        "disk_percent": 13.79,
        "uptime_hours": 2.24,
    }

    monkeypatch.setattr(monitoring, "query_metric", metrics.get)

    response = client.get(ENDPOINT)

    assert response.status_code == 200

    host = response.json()["hosts"][0]

    assert host["hostname"] == "homelab-01"
    assert host["status"] == "online"
    assert host["cpu_percent"] == 13.83
    assert host["memory_percent"] == 36.25
    assert host["disk_percent"] == 13.79
    assert host["uptime_hours"] == 2.24


@pytest.mark.parametrize(
    "availability,expected",
    [(0, "offline"), (None, "unknown")],
)
def test_host_unavailable(monkeypatch, availability, expected):
    def query(name):
        assert name == "up"
        return availability

    monkeypatch.setattr(monitoring, "query_metric", query)

    host = monitoring.get_host_metrics()

    assert host["status"] == expected
    assert host["cpu_percent"] is None
    assert host["memory_percent"] is None
    assert host["disk_percent"] is None
    assert host["uptime_hours"] is None


def test_prometheus_unavailable(client, monkeypatch):
    monkeypatch.setattr(monitoring, "MONITORING_ENABLED", True)

    def unavailable(name):
        raise monitoring.MonitoringError("Connection failed")

    monkeypatch.setattr(monitoring, "get_host_metrics", unavailable_call := lambda: unavailable("up"))

    response = client.get(ENDPOINT)

    assert response.status_code == 503
    assert client.get("/ready").status_code == 200
