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
