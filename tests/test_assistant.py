from threading import Lock
from unittest.mock import Mock

import pytest

from app import assistant, monitoring
from app.routers import assistant as assistant_router


ENDPOINT = "/api/v1/assistant/diagnose"

PAYLOAD = {
    "confirm_external_processing": True
}


@pytest.fixture
def ai_backend(monkeypatch):
    monkeypatch.setattr(
        assistant_router, "ASSISTANT_ENABLED", True
    )

    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", True
    )

    monkeypatch.setattr(
        assistant_router, "last_started", None
    )

    monkeypatch.setattr(
        assistant_router, "diagnosis_lock", Lock()
    )

    monkeypatch.setattr(
        assistant_router,
        "read_api_key",
        lambda: "test-key",
    )

    monkeypatch.setattr(
        monitoring,
        "get_host_metrics",
        lambda: {
            "hostname": "test-server",
            "status": "online",
            "cpu_percent": 15.0,
            "memory_percent": 35.0,
        },
    )

    monkeypatch.setattr(
        monitoring,
        "get_container_metrics",
        lambda: [
            {
                "name": "test-container",
                "cpu_percent": 2.0,
                "memory_mib": 100.0,
            }
        ],
    )

    mocked_diagnosis = Mock(
        return_value="Infraestructura operativa."
    )

    monkeypatch.setattr(
        assistant, "diagnose", mocked_diagnosis
    )

    return mocked_diagnosis


def test_anonymous_rejected(
    anonymous_client, ai_backend
):
    response = anonymous_client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert response.status_code == 401
    ai_backend.assert_not_called()


def test_reader_rejected(reader_client, ai_backend):
    response = reader_client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert response.status_code == 403
    ai_backend.assert_not_called()


def test_csrf_required(client, ai_backend):
    client.headers.pop("X-CSRF-Token", None)

    response = client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert response.status_code == 403
    ai_backend.assert_not_called()


def test_disabled(client, ai_backend, monkeypatch):
    monkeypatch.setattr(
        assistant_router, "ASSISTANT_ENABLED", False
    )

    response = client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert response.status_code == 503
    ai_backend.assert_not_called()


def test_confirmation_required(client, ai_backend):
    response = client.post(
        ENDPOINT,
        json={"confirm_external_processing": False},
    )

    assert response.status_code == 400
    ai_backend.assert_not_called()


def test_confirmation_strict(client, ai_backend):
    response = client.post(
        ENDPOINT,
        json={"confirm_external_processing": "true"},
    )

    assert response.status_code == 422
    ai_backend.assert_not_called()


def test_success(client, ai_backend):
    response = client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["model"] == assistant.CCAD_MODEL

    assert data["diagnosis"] == (
        "Infraestructura operativa."
    )

    assert data["container_references"] == [
        {
            "reference": "container-1",
            "name": "test-container",
        }
    ]

    assert response.headers["Cache-Control"] == "no-store"
    assert "test-key" not in response.text

    ai_backend.assert_called_once()


def test_rate_limit(client, ai_backend):
    first = client.post(
        ENDPOINT, json=PAYLOAD
    )

    second = client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert first.status_code == 200
    assert second.status_code == 429
    assert "Retry-After" in second.headers

    ai_backend.assert_called_once()


def test_concurrent_diagnosis(client, ai_backend):
    with assistant_router.diagnosis_lock:
        response = client.post(
            ENDPOINT, json=PAYLOAD
        )

    assert response.status_code == 429
    ai_backend.assert_not_called()


def test_provider_failure(client, ai_backend):
    ai_backend.side_effect = assistant.AssistantError(
        "Internal provider error"
    )

    response = client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert response.status_code == 503
    assert "Internal provider error" not in response.text
    assert not assistant_router.diagnosis_lock.locked()


def test_monitoring_disabled(
    client, ai_backend, monkeypatch
):
    monkeypatch.setattr(
        monitoring, "MONITORING_ENABLED", False
    )

    response = client.post(
        ENDPOINT, json=PAYLOAD
    )

    assert response.status_code == 503
    ai_backend.assert_not_called()
