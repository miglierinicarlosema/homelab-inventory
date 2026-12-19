from uuid import uuid4

import pytest


API = "/api/v1/devices"


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", ""),
        ("GET", "/1"),
        ("POST", ""),
        ("PATCH", "/1"),
        ("DELETE", "/1"),
    ],
)
def test_anonymous_access_denied(anonymous_client, method, path):
    payload = {
        "hostname": f"test-{uuid4().hex}",
        "device_type": "server",
    }

    response = anonymous_client.request(
        method,
        f"{API}{path}",
        json=payload if method in ("POST", "PATCH") else None,
    )

    assert response.status_code == 401


def test_reader_can_read(reader_client, device):
    response = reader_client.get(API)

    assert response.status_code == 200

    response = reader_client.get(f"{API}/{device['id']}")

    assert response.status_code == 200
    assert response.json()["id"] == device["id"]


@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
def test_reader_cannot_write(reader_client, device, method):
    url = API if method == "POST" else f"{API}/{device['id']}"

    payload = {
        "hostname": f"test-{uuid4().hex}",
        "device_type": "vm",
    }

    response = reader_client.request(
        method,
        url,
        json=payload if method != "DELETE" else None,
    )

    assert response.status_code == 403


@pytest.mark.parametrize("method", ["POST", "PATCH", "DELETE"])
def test_admin_requires_csrf(client, device, method):
    url = API if method == "POST" else f"{API}/{device['id']}"

    payload = {
        "hostname": f"test-{uuid4().hex}",
        "device_type": "vm",
    }

    response = client.request(
        method,
        url,
        headers={"X-CSRF-Token": ""},
        json=payload if method != "DELETE" else None,
    )

    assert response.status_code == 403


def test_admin_invalid_csrf(client, device):
    response = client.patch(
        f"{API}/{device['id']}",
        headers={"X-CSRF-Token": "0" * 64},
        json={"cpu_cores": 4},
    )

    assert response.status_code == 403


def test_admin_invalid_origin(client, device):
    response = client.patch(
        f"{API}/{device['id']}",
        headers={"Origin": "https://invalid.example"},
        json={"cpu_cores": 4},
    )

    assert response.status_code == 403
