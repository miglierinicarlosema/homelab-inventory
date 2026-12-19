import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient


if os.environ.get("TEST_COMPOSE_PROJECT") != "homelab-inventory-test":
    raise RuntimeError(
        "Tests must run in the isolated testing environment"
    )


from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def device(client):
    payload = {
        "hostname": f"test-{uuid4().hex[:12]}",
        "device_type": "server",
        "ip_address": "192.0.2.10",
        "operating_system": "Ubuntu Server",
        "cpu_cores": 2,
        "ram_mb": 4096,
    }

    response = client.post("/api/v1/devices", json=payload)

    assert response.status_code == 201, response.text

    created = response.json()

    try:
        yield created
    finally:
        response = client.delete(
            f"/api/v1/devices/{created['id']}"
        )
        assert response.status_code in (204, 404)
