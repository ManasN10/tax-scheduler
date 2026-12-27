from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Response
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime

from app.auth import FrontDesk, Staff
from app.db import Db
from app.models import Complexity
from app.schemas import (
    AppointmentIn,
    AppointmentOut,
    AppointmentPatch,
    Problem,
    Slot,
    SlotTaken,
    Stale,
)
from app.services import booking

router = APIRouter(prefix="/appointments", tags=["appointments"])
OUTSIDE = "The clinic isn't open for that whole appointment"


def taken(db: Db, after: AwareDatetime, complexity: Complexity) -> JSONResponse:
    body = SlotTaken(
        detail="Someone else has that slot",
        next_slots=booking.open_slots(db, after, complexity),
    )
    return JSONResponse(body.model_dump(mode="json"), 409)


@router.get("")
def list_appointments(
    db: Db, _: Staff, start: AwareDatetime, end: AwareDatetime
) -> list[AppointmentOut]:
    return [booking.to_out(a) for a in booking.between(db, start, end)]


@router.get("/open-slots")
def open_slots(
    db: Db, _: Staff, after: AwareDatetime, complexity: Complexity, count: int = 3
) -> list[Slot]:
    return booking.open_slots(db, after, complexity, min(max(count, 1), 50))


@router.post(
    "",
    status_code=201,
    response_model=AppointmentOut,
    responses={409: {"model": SlotTaken}, 422: {"model": Problem}},
)
def book(db: Db, _: FrontDesk, wanted: AppointmentIn) -> AppointmentOut | JSONResponse:
    try:
        return booking.to_out(booking.book(db, wanted))
    except booking.SlotIsTaken:
        return taken(db, wanted.start, wanted.complexity)
    except booking.OutsideHours as e:
        raise HTTPException(422, OUTSIDE) from e


@router.patch(
    "/{id}",
    response_model=AppointmentOut,
    responses={
        404: {"model": Problem},
        409: {"model": SlotTaken},
        412: {"model": Stale},
        422: {"model": Problem},
    },
)
def change(
    db: Db,
    _: FrontDesk,
    id: int,
    patch: AppointmentPatch,
    if_match: Annotated[int, Header(description="The version you last saw")],
    response: Response,
) -> AppointmentOut | JSONResponse:
    try:
        changed = booking.to_out(booking.change(db, id, if_match, patch))
        response.headers["ETag"] = str(changed.version)
        return changed
    except booking.StaleVersion as e:
        stale = Stale(
            detail="Someone changed this appointment first", current=booking.to_out(e.current)
        )
        return JSONResponse(stale.model_dump(mode="json"), 412)
    except booking.SlotIsTaken:
        current = booking.get(db, id)
        return taken(db, patch.start or current.start, current.complexity)
    except booking.OutsideHours as e:
        raise HTTPException(422, OUTSIDE) from e
    except booking.NotOpen as e:
        raise HTTPException(404, "That appointment is cancelled, checked in or gone") from e
