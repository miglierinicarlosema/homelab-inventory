import pytest

from app import monitoring


ENDPOINT = "/api/v1/monitoring/containers"


def sample(name, container_id, value):
    return {
        "metric": {
            "name": name,
            "id": container_id,
        },
        "value": [1234567890, str(value)],
    }


def mock_queries(monkeypatch, **overrides):
    data = {
        "up": [{"value": [1234567890, "1"]}],
        "last_seen": [
            sample("grafana", "/grafana", 40),
            sample("prometheus", "/prometheus", 41),
        ],
        "cpu_percent": [
            sample("grafana", "/grafana", 1.62),
            sample("prometheus", "/prometheus", 0.55),
        ],
        "memory_mib": [
            sample("grafana", "/grafana", 482.68),
            sample("prometheus", "/prometheus", 59.17),
        ],
    }

    data.update(overrides)

    responses = {
        monitoring.CONTAINER_QUERIES[name]: value
        for name, value in data.items()
    }

    monkeypatch.setattr(
        monitoring,
        "query_vector",
        lambda query: responses[query],
    )


def test_anonymous_access(anonymous_client, monkeypatch):
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )

    def unexpected_query(query):
        pytest.fail("Anonymous request reached Prometheus")

    monkeypatch.setattr(
        monitoring, "query_vector", unexpected_query
    )

    response = anonymous_client.get(ENDPOINT)
    assert response.status_code == 401


def test_disabled(client, monkeypatch):
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", False
    )

    def unexpected_query(query):
        pytest.fail("Disabled monitoring reached Prometheus")

    monkeypatch.setattr(
        monitoring, "query_vector", unexpected_query
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200
    assert response.json() == {
        "status": "disabled",
        "containers": [],
    }


@pytest.mark.parametrize("fixture", ["client", "reader_client"])
def test_container_metrics(request, fixture, monkeypatch):
    client = request.getfixturevalue(fixture)

    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )

    mock_queries(monkeypatch)

    response = client.get(ENDPOINT)

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert len(data["containers"]) == 2

    assert data["containers"][0] == {
        "name": "grafana",
        "cpu_percent": 1.62,
        "memory_mib": 482.68,
        "last_seen_seconds": 40.0,
    }


def test_stale_container(monkeypatch):
    mock_queries(
        monkeypatch,
        last_seen=[
            sample("grafana", "/grafana", 40),
            sample("prometheus", "/prometheus", 181),
        ],
    )

    containers = monitoring.get_container_metrics()

    assert len(containers) == 1
    assert containers[0]["name"] == "grafana"


def test_missing_metrics(monkeypatch):
    mock_queries(
        monkeypatch,
        cpu_percent=[],
        memory_mib=[],
    )

    containers = monitoring.get_container_metrics()

    assert containers[0]["cpu_percent"] is None
    assert containers[0]["memory_mib"] is None


def test_container_restart_identity(monkeypatch):
    mock_queries(
        monkeypatch,
        last_seen=[sample("grafana", "/new-id", 40)],
        cpu_percent=[sample("grafana", "/old-id", 5)],
        memory_mib=[sample("grafana", "/old-id", 500)],
    )

    containers = monitoring.get_container_metrics()

    assert len(containers) == 1
    assert containers[0]["cpu_percent"] is None
    assert containers[0]["memory_mib"] is None


@pytest.mark.parametrize(
    "availability",
    [[], [{"value": [1234567890, "0"]}]],
)
def test_cadvisor_unavailable(client, monkeypatch, availability):
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )

    mock_queries(monkeypatch, up=availability)

    response = client.get(ENDPOINT)

    assert response.status_code == 503
    assert client.get("/ready").status_code == 200


def test_duplicate_name_selects_latest(monkeypatch):
    mock_queries(
        monkeypatch,
        last_seen=[
            sample("grafana", "/old", 162.54),
            sample("grafana", "/new", 42.54),
        ],
        cpu_percent=[
            sample("grafana", "/old", 90),
            sample("grafana", "/new", 2.5),
        ],
        memory_mib=[
            sample("grafana", "/old", 500),
            sample("grafana", "/new", 120),
        ],
    )

    containers = monitoring.get_container_metrics()

    assert containers == [{
        "name": "grafana",
        "cpu_percent": 2.5,
        "memory_mib": 120.0,
        "last_seen_seconds": 42.54,
    }]


def test_duplicate_name_same_age(monkeypatch):
    mock_queries(
        monkeypatch,
        last_seen=[
            sample("grafana", "/one", 40),
            sample("grafana", "/two", 40),
        ],
    )

    with pytest.raises(monitoring.MonitoringError):
        monitoring.get_container_metrics()


def test_invalid_labels(monkeypatch):
    mock_queries(
        monkeypatch,
        last_seen=[
            {
                "metric": {"name": "grafana"},
                "value": [1234567890, "40"],
            }
        ],
    )

    with pytest.raises(monitoring.MonitoringError):
        monitoring.get_container_metrics()


def test_duplicate_sample(monkeypatch):
    mock_queries(
        monkeypatch,
        last_seen=[
            sample("grafana", "/grafana", 40),
            sample("grafana", "/grafana", 40),
        ],
    )

    with pytest.raises(monitoring.MonitoringError):
        monitoring.get_container_metrics()
