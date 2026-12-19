import json
import secrets

from threading import BoundedSemaphore
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request,
    Response,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.settings import APP_ORIGIN, COOKIE_NAME, COOKIE_SECURE
from app.rate_limit import LoginRateLimiter
from app.models.user import User
from app.security import (
    hash_password,
    verify_password,
    needs_rehash,
)
from app.sessions import (
    create_session,
    get_session,
    revoke_session,
    valid_token,
    SESSION_DURATION,
)


router = APIRouter(
    prefix="/api/v1/auth",
    tags=["Authentication"],
)

DatabaseSession = Annotated[Session, Depends(get_db)]



DUMMY_HASH = hash_password(secrets.token_hex(32))
PASSWORD_SLOTS = BoundedSemaphore(2)
LOGIN_LIMITER = LoginRateLimiter()


def require_origin(request: Request):
    if request.headers.get("origin") != APP_ORIGIN:
        raise HTTPException(403, "Invalid request origin")


async def read_credentials(request: Request):
    require_origin(request)

    content_type = request.headers.get("content-type", "")
    if content_type.split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Expected JSON")

    body = bytearray()

    async for chunk in request.stream():
        if len(body) + len(chunk) > 8192:
            raise HTTPException(413, "Request too large")
        body.extend(chunk)

    try:
        data = json.loads(body)

        username = data["username"]
        password = data["password"]

        if not isinstance(username, str):
            raise ValueError()

        if not isinstance(password, str):
            raise ValueError()

        username = username.strip().lower()

        if not 3 <= len(username) <= 64:
            raise ValueError()

        if not 1 <= len(password) <= 128:
            raise ValueError()

        username.encode("utf-8")
        password.encode("utf-8")

        if "\x00" in username:
            raise ValueError()

    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Invalid credentials format")

    return username, password


def require_session(request: Request, db: Session):
    result = get_session(
        db,
        request.cookies.get(COOKIE_NAME),
        touch=True,
    )

    if result is None:
        raise HTTPException(401, "Authentication required")

    session, user = result

    db.expunge(session)
    db.expunge(user)
    db.commit()

    return session, user


def require_csrf(request: Request, session):
    require_origin(request)

    token = request.headers.get("x-csrf-token")

    if not valid_token(token):
        raise HTTPException(403, "Invalid CSRF token")

    if not secrets.compare_digest(token, session.csrf_token):
        raise HTTPException(403, "Invalid CSRF token")


def session_data(session, user):
    return {
        "id": user.id,
        "username": user.username,
        "role": user.role,
        "csrf_token": session.csrf_token,
        "expires_at": session.expires_at,
    }


@router.post("/login")
def login(
    request: Request,
    response: Response,
    db: DatabaseSession,
    credentials: Annotated[tuple, Depends(read_credentials)],
):
    username, password = credentials

    ip = request.client.host if request.client else "unknown"
    retry_after = LOGIN_LIMITER.consume(username, ip)

    if retry_after:
        raise HTTPException(
            429,
            "Too many login attempts",
            headers={"Retry-After": str(retry_after)},
        )

    if not PASSWORD_SLOTS.acquire(blocking=False):
        raise HTTPException(429, "Try again later")

    try:
        user = db.scalar(
            select(User).where(User.username == username)
        )

        active = user is not None and user.is_active

        password_hash = user.password_hash if active else DUMMY_HASH
        verified = verify_password(password, password_hash)

        if not active or not verified:
            raise HTTPException(401, "Invalid credentials")

        if needs_rehash(user.password_hash):
            user.password_hash = hash_password(password)

        revoke_session(
            db,
            request.cookies.get(COOKIE_NAME),
        )

        token, session = create_session(db, user)

        result = session_data(session, user)
        db.commit()

    finally:
        PASSWORD_SLOTS.release()

    response.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
        max_age=int(SESSION_DURATION.total_seconds()),
        path="/",
    )

    response.headers["Cache-Control"] = "no-store"

    return result


@router.get("/me")
def me(
    request: Request,
    response: Response,
    db: DatabaseSession,
):
    session, user = require_session(request, db)

    response.headers["Cache-Control"] = "no-store"

    return session_data(session, user)


@router.post("/logout", status_code=204)
def logout(
    request: Request,
    db: DatabaseSession,
):
    session, _ = require_session(request, db)

    require_csrf(request, session)

    revoke_session(
        db,
        request.cookies.get(COOKIE_NAME),
    )

    db.commit()

    response = Response(status_code=204)

    response.delete_cookie(
        COOKIE_NAME,
        path="/",
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="strict",
    )

    response.headers["Cache-Control"] = "no-store"

    return response
