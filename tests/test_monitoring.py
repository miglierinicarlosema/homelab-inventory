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

    monkeypatch.setattr(
        monitoring, "query_metric",
        lambda name, hostname: metrics[name],
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200

    hosts = response.json()["hosts"]
    assert len(hosts) == 2
    assert hosts[1]["hostname"] == "carlos-a520m-k-v2"
    host = hosts[0]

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
    def query(name, hostname):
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

    monkeypatch.setattr(monitoring, "get_host_metrics", lambda hostname: unavailable("up"))

    response = client.get(ENDPOINT)

    assert response.status_code == 503
    assert client.get("/ready").status_code == 200


def test_multiple_hosts_independent(client, monkeypatch):
    monkeypatch.setattr(monitoring, "MONITORING_ENABLED", True)

    def query(name, hostname):
        if hostname == "carlos-a520m-k-v2":
            assert name == "up"
            return 0

        return 1 if name == "up" else 25.0

    monkeypatch.setattr(monitoring, "query_metric", query)

    response = client.get(ENDPOINT)
    assert response.status_code == 200

    hosts = {
        host["hostname"]: host
        for host in response.json()["hosts"]
    }

    assert hosts["homelab-01"]["status"] == "online"
    assert hosts["homelab-01"]["cpu_percent"] == 25.0

    assert hosts["carlos-a520m-k-v2"]["status"] == "offline"
    assert hosts["carlos-a520m-k-v2"]["cpu_percent"] is None


def test_unknown_monitoring_host():
    with pytest.raises(ValueError):
        monitoring.queries_for_host("unknown-host")


def test_host_queries_are_isolated():
    for hostname in monitoring.HOST_SELECTORS:
        queries = monitoring.queries_for_host(hostname)

        for query in queries.values():
            assert f'job="{hostname}"' in query

            for other in monitoring.HOST_SELECTORS:
                if other != hostname:
                    assert f'job="{other}"' not in query
