import json

import pytest

from unittest.mock import Mock
from urllib.parse import urlsplit, parse_qs
from app import monitoring


@pytest.fixture
def prometheus(monkeypatch):
    connection = Mock()
    response = connection.getresponse.return_value
    response.status = 200

    factory = Mock(return_value=connection)

    monkeypatch.setattr(
        monitoring,
        "HTTPConnection",
        factory,
    )

    return factory, connection, response


def payload(results):
    return json.dumps({
        "status": "success",
        "data": {
            "resultType": "vector",
            "result": results,
        },
    }).encode()


def test_valid_metric(prometheus):
    factory, connection, response = prometheus

    response.read.return_value = payload([
        {"value": [1234567890, "13.834"]}
    ])

    assert monitoring.query_metric("cpu_percent") == 13.83

    factory.assert_called_once_with(
        "prometheus", 9090, timeout=2
    )

    method, path = connection.request.call_args.args

    assert method == "GET"
    assert urlsplit(path).path == "/api/v1/query"

    params = parse_qs(urlsplit(path).query)

    assert params["query"] == [
        monitoring.QUERIES["cpu_percent"]
    ]

    connection.close.assert_called_once()


def test_missing_metric(prometheus):
    _, connection, response = prometheus

    response.read.return_value = payload([])

    assert monitoring.query_metric("up") is None

    connection.close.assert_called_once()


@pytest.mark.parametrize("value", ["NaN", "+Inf", "-Inf"])
def test_nonfinite_metric(prometheus, value):
    _, connection, response = prometheus

    response.read.return_value = payload([
        {"value": [1234567890, value]}
    ])

    assert monitoring.query_metric("up") is None

    connection.close.assert_called_once()


@pytest.mark.parametrize("body", [
    b"invalid json",
    b"{}",
    b'{"status": "error"}',
    payload([
        {"value": [1234567890, "1"]},
        {"value": [1234567890, "2"]},
    ]),
    b"x" * 65537,
])
def test_invalid_response(prometheus, body):
    _, connection, response = prometheus

    response.read.return_value = body

    with pytest.raises(monitoring.MonitoringError):
        monitoring.query_metric("up")

    connection.close.assert_called_once()


def test_http_error(prometheus):
    _, connection, response = prometheus

    response.status = 503

    with pytest.raises(monitoring.MonitoringError):
        monitoring.query_metric("up")

    connection.close.assert_called_once()


def test_connection_timeout(prometheus):
    _, connection, _ = prometheus

    connection.request.side_effect = TimeoutError()

    with pytest.raises(monitoring.MonitoringError):
        monitoring.query_metric("up")

    connection.close.assert_called_once()
