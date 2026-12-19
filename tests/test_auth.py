from uuid import uuid4

import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.create_user import create_user
from app.database import engine
from app.main import app
from app.models.user import User


BASE = "/api/v1/auth"
ORIGIN = "http://localhost:8000"
PASSWORD = "Example-Test-Password-123"
COOKIE = "inventory_session"


@pytest.fixture
def auth_client():
    with TestClient(app, base_url=ORIGIN) as client:
        yield client


@pytest.fixture
def auth_user():
    with Session(engine) as db:
        user = create_user(
            db,
            f"test-{uuid4().hex}",
            PASSWORD,
            "admin",
        )

        user_id = user.id
        username = user.username

        db.commit()

    try:
        yield {"id": user_id, "username": username}
    finally:
        with Session(engine) as db:
            user = db.get(User, user_id)

            if user is not None:
                db.delete(user)
                db.commit()


def login(client, username, password=PASSWORD):
    return client.post(
        f"{BASE}/login",
        headers={"Origin": ORIGIN},
        json={
            "username": username,
            "password": password,
        },
    )


def test_me_without_session(auth_client):
    response = auth_client.get(f"{BASE}/me")

    assert response.status_code == 401


def test_login_and_me(auth_client, auth_user):
    response = login(auth_client, auth_user["username"])

    assert response.status_code == 200
    assert response.json()["role"] == "admin"
    assert response.json()["username"] == auth_user["username"]
    assert "password_hash" not in response.json()
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "samesite=strict" in response.headers["set-cookie"].lower()
    assert response.headers["cache-control"] == "no-store"

    token = auth_client.cookies.get(COOKIE)

    assert token is not None
    assert token not in response.text

    response = auth_client.get(f"{BASE}/me")

    assert response.status_code == 200
    assert response.json()["id"] == auth_user["id"]


@pytest.mark.parametrize("case", ["wrong", "unknown", "inactive"])
def test_invalid_credentials(auth_client, auth_user, case):
    username = auth_user["username"]
    password = PASSWORD

    if case == "wrong":
        password = "Wrong-Password-123"

    elif case == "unknown":
        username = f"unknown-{uuid4().hex}"

    elif case == "inactive":
        with Session(engine) as db:
            user = db.get(User, auth_user["id"])
            user.is_active = False
            db.commit()

    response = login(auth_client, username, password)

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"
    assert auth_client.cookies.get(COOKIE) is None


def test_login_invalid_origin(auth_client, auth_user):
    response = auth_client.post(
        f"{BASE}/login",
        headers={"Origin": "https://invalid.example"},
        json={
            "username": auth_user["username"],
            "password": PASSWORD,
        },
    )

    assert response.status_code == 403


def test_invalid_login_payload(auth_client, auth_user):
    response = auth_client.post(
        f"{BASE}/login",
        headers={"Origin": ORIGIN},
        json={"password": PASSWORD},
    )

    assert response.status_code == 422
    assert PASSWORD not in response.text


def test_logout_requires_csrf(auth_client, auth_user):
    assert login(auth_client, auth_user["username"]).status_code == 200

    response = auth_client.post(
        f"{BASE}/logout",
        headers={"Origin": ORIGIN},
    )

    assert response.status_code == 403
    assert auth_client.get(f"{BASE}/me").status_code == 200


def test_logout_revokes_session(auth_client, auth_user):
    response = login(auth_client, auth_user["username"])

    assert response.status_code == 200

    csrf = response.json()["csrf_token"]
    old_token = auth_client.cookies.get(COOKIE)

    response = auth_client.post(
        f"{BASE}/logout",
        headers={
            "Origin": ORIGIN,
            "X-CSRF-Token": csrf,
        },
    )

    assert response.status_code == 204
    assert auth_client.get(f"{BASE}/me").status_code == 401

    with TestClient(app, base_url=ORIGIN) as replay:
        response = replay.get(
            f"{BASE}/me",
            headers={"Cookie": f"{COOKIE}={old_token}"},
        )

        assert response.status_code == 401


def test_login_rotates_session(auth_client, auth_user):
    assert login(auth_client, auth_user["username"]).status_code == 200

    old_token = auth_client.cookies.get(COOKIE)

    assert login(auth_client, auth_user["username"]).status_code == 200

    new_token = auth_client.cookies.get(COOKIE)

    assert new_token != old_token

    with TestClient(app, base_url=ORIGIN) as replay:
        response = replay.get(
            f"{BASE}/me",
            headers={"Cookie": f"{COOKIE}={old_token}"},
        )

        assert response.status_code == 401


def test_secure_https_session(auth_user, monkeypatch):
    from app.routers import auth

    origin = "https://homelab.example.com"
    cookie_name = "__Host-inventory_session"

    monkeypatch.setattr(auth, "APP_ORIGIN", origin)
    monkeypatch.setattr(auth, "COOKIE_SECURE", True)
    monkeypatch.setattr(auth, "COOKIE_NAME", cookie_name)

    with TestClient(app, base_url=origin) as client:
        response = client.post(
            f"{BASE}/login",
            headers={"Origin": origin},
            json={
                "username": auth_user["username"],
                "password": PASSWORD,
            },
        )

        assert response.status_code == 200

        cookie_header = response.headers["set-cookie"].lower()

        assert cookie_header.startswith(cookie_name.lower() + "=")
        assert "secure" in cookie_header
        assert "httponly" in cookie_header
        assert "samesite=strict" in cookie_header
        assert "path=/" in cookie_header
        assert "domain=" not in cookie_header

        csrf = response.json()["csrf_token"]

        assert client.get(f"{BASE}/me").status_code == 200

        insecure = client.get(
            f"http://homelab.example.com{BASE}/me"
        )

        assert insecure.status_code == 401

        response = client.post(
            f"{BASE}/logout",
            headers={
                "Origin": origin,
                "X-CSRF-Token": csrf,
            },
        )

        assert response.status_code == 204
        assert client.get(f"{BASE}/me").status_code == 401


def test_http_session_activity(auth_client, auth_user):
    from datetime import datetime, timedelta, timezone

    from app.models.auth_session import AuthSession
    from app.sessions import digest_token

    response = login(auth_client, auth_user["username"])
    assert response.status_code == 200

    token = auth_client.cookies.get(COOKIE)
    digest = digest_token(token)

    previous = datetime.now(timezone.utc) - timedelta(minutes=5)

    with Session(engine) as db:
        session = db.get(AuthSession, digest)

        session.last_seen_at = previous
        expiration = session.expires_at
        db.commit()

    response = auth_client.get(f"{BASE}/me")

    assert response.status_code == 200

    with Session(engine) as db:
        session = db.get(AuthSession, digest)

        assert session.last_seen_at > previous
        assert session.expires_at == expiration


def test_http_idle_session_rejected(auth_client, auth_user):
    from datetime import datetime, timedelta, timezone

    from app.models.auth_session import AuthSession
    from app.sessions import digest_token

    response = login(auth_client, auth_user["username"])
    assert response.status_code == 200

    token = auth_client.cookies.get(COOKIE)

    with Session(engine) as db:
        session = db.get(AuthSession, digest_token(token))

        session.last_seen_at = (
            datetime.now(timezone.utc) - timedelta(minutes=20)
        )

        db.commit()

    response = auth_client.get(f"{BASE}/me")

    assert response.status_code == 401
    assert auth_client.get("/api/v1/devices").status_code == 401
