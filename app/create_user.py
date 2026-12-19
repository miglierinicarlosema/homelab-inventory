import argparse
import re
import sys
import warnings
from getpass import getpass, GetPassWarning

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import engine
from app.models.user import User
from app.security import hash_password


def create_user(
    db: Session,
    username: str,
    password: str,
    role: str = "reader",
) -> User:

    username = username.strip().lower()

    if not re.fullmatch(
        r"[a-z0-9][a-z0-9_.-]{2,63}",
        username,
    ):
        raise ValueError("Invalid username")

    if not 15 <= len(password) <= 128:
        raise ValueError(
            "Password must contain 15 to 128 characters"
        )

    if role not in ("admin", "reader"):
        raise ValueError("Invalid role")

    user = User(
        username=username,
        password_hash=hash_password(password),
        role=role,
    )

    db.add(user)
    db.flush()

    return user


def main():
    parser = argparse.ArgumentParser(
        description="Create an inventory user"
    )

    parser.add_argument("username")
    parser.add_argument(
        "--role",
        choices=["admin", "reader"],
        default="reader",
    )

    args = parser.parse_args()

    if not sys.stdin.isatty():
        parser.error("An interactive terminal is required")

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", GetPassWarning)
            password = getpass("Password: ")
            confirmation = getpass("Confirm password: ")
    except (GetPassWarning, EOFError, KeyboardInterrupt):
        parser.exit(1, "\nPassword input cancelled\n")

    if password != confirmation:
        parser.error("Passwords do not match")

    try:
        with Session(engine) as db:
            user = create_user(
                db,
                args.username,
                password,
                args.role,
            )

            username = user.username
            db.commit()

        print(f"User created: {username} ({args.role})")

    except ValueError as exc:
        parser.error(str(exc))

    except IntegrityError:
        parser.exit(
            1,
            "Could not create user: database constraint violation\n",
        )


if __name__ == "__main__":
    main()
