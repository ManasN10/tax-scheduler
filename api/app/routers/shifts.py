from fastapi import APIRouter, HTTPException
from pydantic import AwareDatetime
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import Range

from app.auth import Coordinator, Staff
from app.db import Db
from app.models import Assignment, Shift
from app.schemas import AssignedOut, Problem, ShiftOut, ShiftPatch

router = APIRouter(prefix="/shifts", tags=["schedule"])


@router.get("")
def list_shifts(
    db: Db, _: Staff, start: AwareDatetime | None = None, end: AwareDatetime | None = None
) -> list[ShiftOut]:
    """Every shift, or only those that touch the given time."""
    shifts = db.scalars(
        select(Shift)
        .where(Shift.during.op("&&")(Range(start, end)))
        .order_by(Shift.during, Shift.role, Shift.min_cert, Shift.id)
    ).all()
    placed: dict[int, list[AssignedOut]] = {}
    for a in db.scalars(select(Assignment).order_by(Assignment.volunteer_id)):
        placed.setdefault(a.shift_id, []).append(AssignedOut.model_validate(a))
    return [
        ShiftOut.model_validate(
            {
                **{f: getattr(s, f) for f in ("id", "role", "min_cert", "needed")},
                "start": s.during.lower,
                "end": s.during.upper,
                "assigned": placed.get(s.id, []),
            }
        )
        for s in shifts
    ]


@router.patch("/{id}", status_code=204, responses={404: {"model": Problem}})
def change_seats(db: Db, _: Coordinator, id: int, patch: ShiftPatch) -> None:
    """Ask for more or fewer people on a shift."""
    changed = db.scalar(
        update(Shift).where(Shift.id == id).values(needed=patch.needed).returning(Shift.id)
    )
    db.commit()
    if changed is None:
        raise HTTPException(404, "No such shift")
