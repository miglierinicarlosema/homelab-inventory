def test_create_and_get_device(client, device):
    response = client.get(
        f"/api/v1/devices/{device['id']}"
    )

    assert response.status_code == 200
    assert response.json()["hostname"] == device["hostname"]
    assert response.json()["ram_mb"] == 4096


def test_update_device(client, device):
    response = client.patch(
        f"/api/v1/devices/{device['id']}",
        json={"ram_mb": 8192, "cpu_cores": 4},
    )

    assert response.status_code == 200
    assert response.json()["ram_mb"] == 8192
    assert response.json()["cpu_cores"] == 4


def test_delete_device(client, device):
    url = f"/api/v1/devices/{device['id']}"

    response = client.delete(url)

    assert response.status_code == 204
    assert client.get(url).status_code == 404
