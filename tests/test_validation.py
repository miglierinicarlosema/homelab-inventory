from uuid import uuid4

import pytest


def test_duplicate_hostname(client, device):
    response = client.post(
        "/api/v1/devices",
        json={
            "hostname": device["hostname"].upper(),
            "device_type": "server",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Hostname already registered"


def test_normalize_hostname(client, device):
    response = client.patch(
        f"/api/v1/devices/{device['id']}",
        json={
            "hostname": f" {device['hostname'].upper()} ",
        },
    )

    assert response.status_code == 200
    assert response.json()["hostname"] == device["hostname"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("device_type", "virtual-machine"),
        ("cpu_cores", -1),
        ("ram_mb", 0),
        ("ip_address", "999.999.999.999"),
    ],
)
def test_invalid_device(client, field, value):
    payload = {
        "hostname": f"test-{uuid4().hex}",
        "device_type": "server",
    }

    payload[field] = value

    response = client.post("/api/v1/devices", json=payload)

    try:
        assert response.status_code == 422
    finally:
        if response.status_code == 201:
            client.delete(
                f"/api/v1/devices/{response.json()['id']}"
            )
