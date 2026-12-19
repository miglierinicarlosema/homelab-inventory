from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from sqlalchemy.orm import Session

from app.create_user import create_user
from app.database import engine
from app.sessions import (
    create_session,
    digest_token,
    get_session,
    revoke_session,
)


@pytest.fixture
def db_user():
    with Session(engine) as db:
        user = create_user(
            db,
            f"test-{uuid4().hex}",
            "Example-Test-Password-123",
        )

        yield db, user

        db.rollback()


def test_create_session(db_user):
    db, user = db_user
    token, session = create_session(db, user)

    assert len(token) == 64
    assert session.token_digest == digest_token(token)
    assert session.token_digest != token
    assert len(session.csrf_token) == 64
    assert session.user_id == user.id
    assert session.expires_at > datetime.now(timezone.utc)

    result = get_session(db, token)

    assert result is not None
    assert result[1].id == user.id


def test_unique_session_tokens(db_user):
    db, user = db_user

    token1, session1 = create_session(db, user)
    token2, session2 = create_session(db, user)

    assert token1 != token2
    assert session1.csrf_token != session2.csrf_token


def test_expired_session(db_user):
    db, user = db_user
    token, session = create_session(db, user)

    session.expires_at = (
        datetime.now(timezone.utc) - timedelta(minutes=1)
    )

    db.flush()

    assert get_session(db, token) is None


def test_revoke_session(db_user):
    db, user = db_user
    token, _ = create_session(db, user)

    revoke_session(db, token)

    assert get_session(db, token) is None


def test_inactive_user_session(db_user):
    db, user = db_user
    token, _ = create_session(db, user)

    user.is_active = False
    db.flush()

    assert get_session(db, token) is None


def test_reject_invalid_tokens(db_user):
    db, _ = db_user

    for token in (None, "", "invalid", "x" * 1000):
        assert get_session(db, token) is None


def test_unknown_token(db_user):
    db, _ = db_user

    assert get_session(db, "0" * 64) is None


def test_reject_inactive_user(db_user):
    db, user = db_user

    user.is_active = False
    db.flush()

    with pytest.raises(ValueError):
        create_session(db, user)


def test_idle_session_expires(db_user):
    db, user = db_user
    token, session = create_session(db, user)

    session.last_seen_at = (
        datetime.now(timezone.utc) - timedelta(minutes=16)
    )

    db.flush()

    assert get_session(db, token) is None


def test_session_activity_refresh(db_user):
    db, user = db_user
    token, session = create_session(db, user)

    previous = datetime.now(timezone.utc) - timedelta(minutes=5)

    session.last_seen_at = previous
    original_expiration = session.expires_at

    db.flush()

    result = get_session(db, token, touch=True)

    assert result is not None
    assert result[0].last_seen_at > previous
    assert result[0].expires_at == original_expiration


def test_touch_cannot_restore_expired_session(db_user):
    db, user = db_user
    token, session = create_session(db, user)

    session.last_seen_at = (
        datetime.now(timezone.utc) - timedelta(minutes=20)
    )

    db.flush()

    assert get_session(db, token, touch=True) is None


def test_purge_expired_sessions(db_user):
    from app.models.auth_session import AuthSession
    from app.sessions import purge_expired_sessions

    db, user = db_user

    _, valid = create_session(db, user)
    _, expired = create_session(db, user)
    _, inactive = create_session(db, user)

    expired.expires_at = (
        datetime.now(timezone.utc) - timedelta(minutes=1)
    )

    inactive.last_seen_at = (
        datetime.now(timezone.utc) - timedelta(minutes=20)
    )

    valid_digest = valid.token_digest
    expired_digest = expired.token_digest
    inactive_digest = inactive.token_digest

    db.flush()

    removed = purge_expired_sessions(db)

    assert removed >= 2

    assert db.get(AuthSession, valid_digest) is not None
    assert db.get(AuthSession, expired_digest) is None
    assert db.get(AuthSession, inactive_digest) is None
