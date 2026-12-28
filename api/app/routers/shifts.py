from fastapi import APIRouter
from pydantic import AwareDatetime
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import Range

from app.auth import Staff
from app.db import Db
from app.models import Assignment, Shift
from app.schemas import AssignedOut, ShiftOut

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
