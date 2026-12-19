import os

from contextlib import contextmanager
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session


if os.environ.get("TEST_COMPOSE_PROJECT") != "homelab-inventory-test":
    raise RuntimeError(
        "Tests must run in the isolated testing environment"
    )


from app.main import app
from app.create_user import create_user
from app.database import engine
from app.models.user import User


@contextmanager
def authenticated_client(role):
    password = "Example-Test-Password-123"

    with Session(engine) as db:
        user = create_user(
            db,
            f"test-{uuid4().hex}",
            password,
            role,
        )

        user_id = user.id
        username = user.username
        db.commit()

    try:
        with TestClient(
            app,
            base_url="http://localhost:8000",
        ) as test_client:

            response = test_client.post(
                "/api/v1/auth/login",
                headers={"Origin": "http://localhost:8000"},
                json={
                    "username": username,
                    "password": password,
                },
            )

            assert response.status_code == 200, response.text

            test_client.headers.update({
                "Origin": "http://localhost:8000",
                "X-CSRF-Token": response.json()["csrf_token"],
            })

            yield test_client

    finally:
        with Session(engine) as db:
            user = db.get(User, user_id)

            if user is not None:
                db.delete(user)
                db.commit()


@pytest.fixture
def client():
    with authenticated_client("admin") as test_client:
        yield test_client


@pytest.fixture
def reader_client():
    with authenticated_client("reader") as test_client:
        yield test_client


@pytest.fixture
def anonymous_client():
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


@pytest.fixture(autouse=True)
def reset_login_rate_limiter(monkeypatch):
    from app.routers import auth
    from app.rate_limit import LoginRateLimiter

    monkeypatch.setattr(
        auth,
        "LOGIN_LIMITER",
        LoginRateLimiter(),
    )
