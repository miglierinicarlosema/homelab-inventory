import json

from unittest.mock import Mock
from urllib.parse import urlsplit, parse_qs

import pytest

from app import history, monitoring


ENDPOINT = "/api/v1/monitoring/history"


@pytest.mark.parametrize(
    "period,expected_points",
    [
        ("1h", 61),
        ("6h", 121),
        ("24h", 145),
        ("7d", 169),
    ],
)
def test_history_periods(
    monkeypatch, period, expected_points
):
    query = Mock(return_value=[])

    monkeypatch.setattr(
        history, "query_range", query
    )

    result = history.get_history(period)

    assert result["status"] == "ok"
    assert result["period"] == period
    assert query.call_count == 3

    for series in result["series"].values():
        assert len(series["points"]) == expected_points

        assert series["statistics"]["samples"] == 0


def test_history_statistics():
    result = history.build_series(
        [[60, "10"], [120, "20"], [180, "30"]],
        60, 180, 60,
    )

    assert result["statistics"] == {
        "min": 10.0,
        "max": 30.0,
        "avg": 20.0,
        "samples": 3,
    }


def test_missing_and_invalid_samples():
    result = history.build_series(
        [
            [60, "NaN"],
            [120, "+Inf"],
            [180, "101"],
            [240, "-1"],
            [360, "0"],
        ],
        60, 360, 60,
    )

    values = [
        point["value"] for point in result["points"]
    ]

    assert values == [
        None, None, None, None, None, 0.0
    ]

    assert result["statistics"]["samples"] == 1


@pytest.mark.parametrize(
    "samples",
    [
        [[60, "10"], [60, "20"]],
        [[61, "10"]],
        [[60, "invalid"]],
    ],
)
def test_invalid_sample_rejected(samples):
    with pytest.raises(monitoring.MonitoringError):
        history.build_series(
            samples, 60, 180, 60
        )


@pytest.fixture
def prometheus_connection(monkeypatch):
    connection = Mock()

    monkeypatch.setattr(
        history,
        "HTTPConnection",
        Mock(return_value=connection),
    )

    return connection


def test_query_range(prometheus_connection):
    response = prometheus_connection.getresponse.return_value
    response.status = 200

    response.read.return_value = json.dumps({
        "status": "success",
        "data": {
            "resultType": "matrix",
            "result": [
                {
                    "values": [[60, "15.5"]]
                }
            ],
        },
    }).encode()

    result = history.query_range(
        "cpu_percent", 60, 180, 60
    )

    assert result == [[60, "15.5"]]

    args = prometheus_connection.request.call_args.args

    assert args[0] == "GET"

    url = urlsplit(args[1])

    assert url.path == "/api/v1/query_range"

    params = parse_qs(url.query)

    assert params["start"] == ["60"]
    assert params["end"] == ["180"]
    assert params["step"] == ["60"]

    prometheus_connection.close.assert_called_once()


def test_prometheus_failure(prometheus_connection):
    prometheus_connection.getresponse.return_value.status = 503

    with pytest.raises(monitoring.MonitoringError):
        history.query_range(
            "memory_percent", 60, 180, 60
        )

    prometheus_connection.close.assert_called_once()


def test_history_anonymous_rejected(anonymous_client):
    response = anonymous_client.get(ENDPOINT)

    assert response.status_code == 401


def test_history_disabled(client, monkeypatch):
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", False
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 200

    assert response.json() == {
        "status": "disabled",
        "series": {},
    }


@pytest.mark.parametrize(
    "fixture_name",
    ["client", "reader_client"],
)
def test_history_authenticated(
    request, monkeypatch, fixture_name
):
    client = request.getfixturevalue(fixture_name)

    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )

    backend = Mock(return_value={
        "status": "ok",
        "period": "24h",
        "series": {},
    })

    monkeypatch.setattr(
        history, "get_history", backend
    )

    response = client.get(
        ENDPOINT,
        params={"period": "24h"},
    )

    assert response.status_code == 200
    assert response.json()["period"] == "24h"
    assert response.headers["Cache-Control"] == "no-store"

    backend.assert_called_once_with("24h", "homelab-01")


def test_invalid_period(client):
    response = client.get(
        ENDPOINT,
        params={"period": "30d"},
    )

    assert response.status_code == 422


def test_history_unavailable(client, monkeypatch):
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )

    monkeypatch.setattr(
        history,
        "get_history",
        Mock(side_effect=monitoring.MonitoringError(
            "Internal error"
        )),
    )

    response = client.get(ENDPOINT)

    assert response.status_code == 503
    assert "Internal error" not in response.text


def test_history_second_host(client, monkeypatch):
    monkeypatch.setattr(monitoring, "MONITORING_ENABLED", True)

    backend = Mock(return_value={
        "status": "ok",
        "hostname": "carlos-a520m-k-v2",
        "series": {},
    })

    monkeypatch.setattr(history, "get_history", backend)

    response = client.get(ENDPOINT, params={
        "period": "6h",
        "hostname": "carlos-a520m-k-v2",
    })

    assert response.status_code == 200
    backend.assert_called_once_with(
        "6h", "carlos-a520m-k-v2"
    )


def test_history_unknown_host(client):
    response = client.get(ENDPOINT, params={
        "hostname": "unknown-host",
    })

    assert response.status_code == 422


def test_history_host_query_isolation(prometheus_connection):
    response = prometheus_connection.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps({
        "status": "success",
        "data": {
            "resultType": "matrix",
            "result": [],
        },
    }).encode()

    history.query_range(
        "cpu_percent", 60, 180, 60,
        "carlos-a520m-k-v2",
    )

    args = prometheus_connection.request.call_args.args
    query = parse_qs(urlsplit(args[1]).query)["query"][0]

    assert 'job="carlos-a520m-k-v2"' in query
    assert 'up{job="carlos-a520m-k-v2"}' in query
    assert 'job="homelab-01"' not in query
