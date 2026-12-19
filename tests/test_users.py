from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.create_user import create_user
from app.database import engine
from app.security import verify_password


def test_create_user():
    password = "Example-Test-Password-123"

    with Session(engine) as db:
        user = create_user(
            db,
            f"Test-{uuid4().hex}",
            password,
        )

        assert user.id is not None
        assert user.username.startswith("test-")
        assert user.role == "reader"
        assert user.is_active is True
        assert user.password_hash != password
        assert verify_password(
            password,
            user.password_hash,
        )


@pytest.mark.parametrize(
    "username,password,role",
    [
        ("ab", "Example-Test-Password-123", "reader"),
        ("test-user", "short", "reader"),
        ("test-user", "Example-Test-Password-123", "root"),
    ],
)
def test_invalid_user(username, password, role):
    with Session(engine) as db:
        with pytest.raises(ValueError):
            create_user(db, username, password, role)


def test_duplicate_username():
    username = f"test-{uuid4().hex}"
    password = "Example-Test-Password-123"

    with Session(engine) as db:
        create_user(db, username, password)

        with pytest.raises(IntegrityError):
            create_user(db, username, password)

        db.rollback()
