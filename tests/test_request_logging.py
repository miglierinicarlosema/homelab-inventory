import logging
import re

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.request_logging import RequestLoggingMiddleware


def create_test_app():
    app = FastAPI()
    app.add_middleware(RequestLoggingMiddleware)

    @app.post("/devices/{device_id}", status_code=201)
    def device(device_id: str):
        return {"status": "ok"}

    @app.get("/failure")
    def failure():
        raise RuntimeError("private-exception-message")

    return app


def request_records(caplog):
    return [
        record for record in caplog.records
        if record.name == "uvicorn.error"
        and record.getMessage().startswith("HOMELAB_HTTP ")
    ]


def test_request_log_privacy(caplog):
    caplog.set_level(logging.INFO, logger="uvicorn.error")

    with TestClient(create_test_app()) as client:
        response = client.post(
            "/devices/private-id",
            params={"token": "private-query"},
            headers={
                "Authorization": "Bearer private-token",
                "Cookie": "session=private-session",
                "X-Forwarded-For": "192.0.2.10",
            },
            json={"password": "private-password"},
        )

    assert response.status_code == 201

    records = request_records(caplog)
    assert len(records) == 1

    record = records[0]
    message = record.getMessage()

    assert record.levelno == logging.INFO

    assert re.fullmatch(
        r"HOMELAB_HTTP method=POST "
        r"route=/devices/\{device_id\} "
        r"status=201 duration_ms=\d+",
        message,
    )

    for secret in (
        "private-id",
        "private-query",
        "private-token",
        "private-session",
        "private-password",
        "192.0.2.10",
    ):
        assert secret not in message


def test_unknown_route_is_sanitized(caplog):
    caplog.set_level(logging.INFO, logger="uvicorn.error")

    with TestClient(create_test_app()) as client:
        response = client.get("/private-unknown-path")

    assert response.status_code == 404

    records = request_records(caplog)

    assert len(records) == 1
    assert records[0].levelno == logging.WARNING
    assert "route=- status=404" in records[0].getMessage()
    assert "private-unknown-path" not in records[0].getMessage()


def test_server_error_is_sanitized(caplog):
    caplog.set_level(logging.INFO, logger="uvicorn.error")

    with TestClient(
        create_test_app(),
        raise_server_exceptions=False,
    ) as client:
        response = client.get("/failure")

    assert response.status_code == 500

    records = request_records(caplog)

    assert len(records) == 1
    assert records[0].levelno == logging.ERROR
    assert "route=/failure status=500" in records[0].getMessage()
    assert "private-exception-message" not in records[0].getMessage()
