from fastapi import APIRouter, HTTPException, Response

from app.auth import Coordinator, FrontDesk, Preparer, Staff
from app.db import Db
from app.models import QueueEntry
from app.schemas import CheckIn, Problem, QueueEntryOut
from app.services import booking, queue

router = APIRouter(prefix="/queue", tags=["queue"])
NOT_HERE = "That guest isn't with a preparer"


@router.get("", response_model=list[QueueEntryOut])
def list_queue(db: Db, _: Staff) -> list[QueueEntry]:
    return queue.active(db)


@router.post(
    "/checkin",
    status_code=201,
    response_model=QueueEntryOut,
    responses={409: {"model": Problem}},
)
def check_in(db: Db, _: FrontDesk, guest: CheckIn) -> QueueEntry:
    if guest.complexity is not None:
        return queue.walk_in(db, guest.complexity, guest.language)
    assert guest.appointment_id is not None
    try:
        return booking.check_in(db, guest.appointment_id)
    except booking.NotOpen as e:
        raise HTTPException(409, "That appointment is cancelled, checked in or gone") from e


@router.post(
    "/next",
    response_model=QueueEntryOut,
    responses={204: {"description": "Nobody waiting fits"}, 409: {"model": Problem}},
)
def next_guest(db: Db, me: Preparer) -> QueueEntry | Response:
    assert me.volunteer_id is not None
    try:
        return queue.call_next(db, me.volunteer_id) or Response(status_code=204)
    except queue.AlreadyHelping as e:
        raise HTTPException(409, "Finish with your current guest first") from e


@router.post("/{id}/finish", status_code=204, responses={409: {"model": Problem}})
def finish(db: Db, me: Staff, id: int) -> None:
    if me.role == "CHECK_IN":
        raise HTTPException(403, "Only the preparer or a coordinator can finish a guest")
    if not queue.finish(db, id, me.volunteer_id if me.role == "PREPARER" else None):
        raise HTTPException(409, NOT_HERE)


@router.post("/{id}/return", status_code=204, responses={409: {"model": Problem}})
def return_to_front(db: Db, _: Coordinator, id: int) -> None:
    """For when a preparer has to leave partway through."""
    if not queue.return_to_front(db, id):
        raise HTTPException(409, NOT_HERE)
