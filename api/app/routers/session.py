from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from app import auth
from app.db import Db
from app.models import Volunteer
from app.schemas import Me, SignIn

router = APIRouter(prefix="/session", tags=["session"])


@router.get("")
def who_am_i(me: Annotated[Me, Depends(auth.current)]) -> Me:
    return me


@router.post("")
def sign_in(db: Db, request: Request, response: Response, wanted: SignIn) -> Me:
    me = Me(role=wanted.role)
    if wanted.role == "PREPARER":
        volunteer = db.get(Volunteer, wanted.volunteer_id)
        if volunteer is None:
            raise HTTPException(404, "No such volunteer")
        me = Me(role=wanted.role, volunteer_id=volunteer.id, display_name=volunteer.display_name)
    auth.sign_in(response, request, me)
    return me


@router.delete("", status_code=204)
def sign_out(response: Response) -> None:
    auth.sign_out(response)
