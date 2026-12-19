import pytest


def test_list_devices(client, device):
    response = client.get("/api/v1/devices")

    assert response.status_code == 200
    assert any(
        item["id"] == device["id"]
        for item in response.json()
    )


@pytest.mark.parametrize(
    "device_id,expected_status",
    [
        (0, 422),
        (-1, 422),
        (9223372036854775807, 404),
        (9223372036854775808, 422),
    ],
)
def test_device_id_boundaries(client, device_id, expected_status):
    response = client.get(f"/api/v1/devices/{device_id}")

    assert response.status_code == expected_status
