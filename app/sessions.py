import hashlib
import re
import secrets

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, func
from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession
from app.models.user import User


SESSION_DURATION = timedelta(hours=1)
IDLE_TIMEOUT = timedelta(minutes=15)


def digest_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def valid_token(token: str | None) -> bool:
    return (
        isinstance(token, str)
        and re.fullmatch(r"[0-9a-f]{64}", token) is not None
    )


def create_session(
    db: Session,
    user: User,
) -> tuple[str, AuthSession]:

    if not user.is_active:
        raise ValueError("Inactive user")

    token = secrets.token_hex(32)

    session = AuthSession(
        token_digest=digest_token(token),
        user_id=user.id,
        csrf_token=secrets.token_hex(32),
        expires_at=(
            datetime.now(timezone.utc) + SESSION_DURATION
        ),
    )

    db.add(session)
    db.flush()

    return token, session


def get_session(
    db: Session,
    token: str | None,
    *,
    touch: bool = False,
) -> tuple[AuthSession, User] | None:

    if not valid_token(token):
        return None

    statement = (
        select(AuthSession, User)
        .join(User, AuthSession.user_id == User.id)
        .where(
            AuthSession.token_digest == digest_token(token),
            AuthSession.expires_at > func.now(),
            AuthSession.last_seen_at > func.now() - IDLE_TIMEOUT,
            User.is_active.is_(True),
        )
    )

    if touch:
        statement = statement.with_for_update(of=AuthSession)

    result = db.execute(statement).one_or_none()

    if result is None:
        return None

    session, user = result

    if touch:
        session.last_seen_at = datetime.now(timezone.utc)
        db.flush()

    return session, user


def revoke_session(
    db: Session,
    token: str | None,
) -> None:

    if not valid_token(token):
        return

    db.execute(
        delete(AuthSession).where(
            AuthSession.token_digest == digest_token(token)
        )
    )


def purge_expired_sessions(db: Session) -> int:
    statement = delete(AuthSession).where(
        (AuthSession.expires_at <= func.now())
        | (
            AuthSession.last_seen_at
            <= func.now() - IDLE_TIMEOUT
        )
    )

    result = db.execute(statement)

    return result.rowcount
