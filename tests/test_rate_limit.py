from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.rate_limit import LoginRateLimiter


def test_per_user_limit():
    limiter = LoginRateLimiter()

    for i in range(5):
        assert limiter.consume("test-user", f"192.0.2.{i+1}") == 0

    assert limiter.consume("test-user", "192.0.2.10") > 0


def test_per_ip_limit():
    limiter = LoginRateLimiter()

    for i in range(20):
        assert limiter.consume(f"user-{i}", "192.0.2.1") == 0

    assert limiter.consume("other-user", "192.0.2.1") > 0


def test_global_limit():
    limiter = LoginRateLimiter()

    for i in range(60):
        assert limiter.consume(f"user-{i}", f"192.0.2.{i+1}") == 0

    assert limiter.consume("other-user", "192.0.2.100") > 0


def test_rate_limit_expires():
    current_time = [0.0]

    limiter = LoginRateLimiter(
        clock=lambda: current_time[0],
    )

    for _ in range(5):
        assert limiter.consume("test-user", "192.0.2.1") == 0

    assert limiter.consume("test-user", "192.0.2.1") == 60

    current_time[0] = 61.0

    assert limiter.consume("test-user", "192.0.2.1") == 0


def test_login_http_rate_limit():
    username = f"unknown-{uuid4().hex}"

    with TestClient(
        app,
        base_url="http://localhost:8000",
    ) as client:

        for _ in range(5):
            response = client.post(
                "/api/v1/auth/login",
                headers={"Origin": "http://localhost:8000"},
                json={
                    "username": username,
                    "password": "Example-Wrong-Password",
                },
            )

            assert response.status_code == 401

        response = client.post(
            "/api/v1/auth/login",
            headers={"Origin": "http://localhost:8000"},
            json={
                "username": username,
                "password": "Example-Wrong-Password",
            },
        )

        assert response.status_code == 429
        assert int(response.headers["Retry-After"]) > 0
