from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.routers.auth import require_session, require_csrf


DatabaseSession = Annotated[Session, Depends(get_db)]


def get_authenticated_session(
    request: Request,
    response: Response,
    db: DatabaseSession,
):
    result = require_session(request, db)

    response.headers["Cache-Control"] = "no-store"

    return result


AuthenticatedSession = Annotated[
    tuple,
    Depends(get_authenticated_session),
]


def require_admin_write(
    request: Request,
    authentication: AuthenticatedSession,
):
    session, user = authentication

    if user.role != "admin":
        raise HTTPException(403, "Administrator role required")

    require_csrf(request, session)
