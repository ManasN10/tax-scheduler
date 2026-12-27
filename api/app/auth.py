"""Role sign-in for the demo: a signed cookie, no passwords and no personal accounts."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response
from itsdangerous import BadSignature, URLSafeTimedSerializer

from app.config import settings
from app.schemas import Me, UserRole

COOKIE = "clinic_session"
TWELVE_HOURS = 12 * 3600


def _signer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(settings().session_secret, salt="session")


def sign_in(response: Response, request: Request, me: Me) -> None:
    response.set_cookie(
        COOKIE,
        _signer().dumps(me.model_dump()),
        max_age=TWELVE_HOURS,
        httponly=True,
        samesite="lax",
        secure=request.url.scheme == "https",
    )


def sign_out(response: Response) -> None:
    response.delete_cookie(COOKIE)


def current(request: Request) -> Me:
    try:
        return Me(**_signer().loads(request.cookies.get(COOKIE, ""), max_age=TWELVE_HOURS))
    except BadSignature:
        return Me()


def require(*roles: UserRole) -> Callable[[Me], Me]:
    def check(me: Annotated[Me, Depends(current)]) -> Me:
        if me.role is None:
            raise HTTPException(401, "Sign in first")
        if me.role not in roles:
            raise HTTPException(403, f"This needs the role: {' or '.join(roles)}")
        return me

    return check


Coordinator = Annotated[Me, Depends(require("COORDINATOR"))]
FrontDesk = Annotated[Me, Depends(require("CHECK_IN", "COORDINATOR"))]
Preparer = Annotated[Me, Depends(require("PREPARER"))]
Staff = Annotated[Me, Depends(require("COORDINATOR", "CHECK_IN", "PREPARER"))]
