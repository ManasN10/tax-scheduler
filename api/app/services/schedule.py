"""Loads a week from the database, runs the solver in the background and saves the result."""

import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import delete, insert, select, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.db import engine
from app.models import (
    Assignment,
    Availability,
    Clinic,
    JobStatus,
    ScheduleJob,
    Shift,
    Source,
    Volunteer,
)
from app.schemas import Conflict, ScheduleResult
from app.services import checker
from app.services.explain import explain
from app.services.roster import Job, Person, Roster, Window
from app.services.solver import solve

log = logging.getLogger(__name__)
worker = ThreadPoolExecutor(1, thread_name_prefix="solver")


def window(during: Range[datetime]) -> Window:
    assert during.lower and during.upper
    return Window(during.lower, during.upper)


def week_of(day: datetime, timezone: str) -> tuple[datetime, datetime]:
    """Monday to Monday, in the clinic's own time."""
    local = day.astimezone(ZoneInfo(timezone)).replace(hour=0, minute=0, second=0, microsecond=0)
    monday = local - timedelta(days=local.weekday())
    return monday, monday + timedelta(days=7)


def timezone(db: Session) -> str:
    return db.scalar(select(Clinic.timezone)) or "UTC"


def load(db: Session, start: datetime, end: datetime) -> tuple[Roster, dict[Source, checker.Pairs]]:
    """The week's roster, with hand-placed people pinned, and everyone placed so far."""
    shifts = db.scalars(
        select(Shift)
        .where(Shift.during.op("&&")(Range(start, end)))
        .order_by(Shift.during, Shift.role, Shift.min_cert, Shift.id)
    ).all()
    free: dict[int, list[tuple[Window, int]]] = {}
    for a in db.scalars(select(Availability)):
        free.setdefault(a.volunteer_id, []).append((window(a.during), a.preference))
    placed: dict[Source, checker.Pairs] = {source: set() for source in Source}
    for a_ in db.scalars(select(Assignment).where(Assignment.shift_id.in_([s.id for s in shifts]))):
        placed[a_.source].add((a_.shift_id, a_.volunteer_id))
    roster = Roster(
        people=tuple(
            Person(
                id=v.id,
                name=v.display_name,
                cert=v.cert_level,
                can_review=v.can_review,
                max_minutes=int(v.max_hours * 60),
                languages=tuple(v.languages),
                free=tuple(free.get(v.id, [])),
            )
            for v in db.scalars(select(Volunteer).order_by(Volunteer.id))
        ),
        jobs=tuple(Job(s.id, window(s.during), s.role, s.min_cert, s.needed) for s in shifts),
        timezone=timezone(db),
        pinned=frozenset(placed[Source.MANUAL]),
    )
    return roster, placed


def start_job(db: Session, day: datetime) -> int:
    job = ScheduleJob()
    db.add(job)
    db.commit()
    start, end = week_of(day, timezone(db))
    worker.submit(_run, job.id, start, end)
    return job.id


def _run(job_id: int, start: datetime, end: datetime) -> None:
    with Session(engine()) as db:
        try:
            result = _solve_and_save(db, start, end)
            values = {"status": JobStatus.DONE, "result": result.model_dump(mode="json")}
        except Exception:
            log.exception("Schedule job %s failed", job_id)
            db.rollback()
            values = {"status": JobStatus.FAILED}
        db.execute(update(ScheduleJob).where(ScheduleJob.id == job_id).values(values))
        db.commit()


def _solve_and_save(db: Session, start: datetime, end: datetime) -> ScheduleResult:
    roster, _ = load(db, start, end)
    db.rollback()  # don't hold a transaction open while solving
    found = solve(roster)
    if found.status == "OUT_OF_TIME":
        late = Conflict(rules=[], message="No schedule turned up in 20 seconds. Try again.")
        return ScheduleResult(solved=False, optimal=False, seconds=found.seconds, conflicts=[late])
    if found.status == "INFEASIBLE":
        conflicts = [Conflict(rules=list(c.rules), message=c.message) for c in explain(roster)]
        return ScheduleResult(
            solved=False, optimal=False, seconds=found.seconds, conflicts=conflicts
        )
    now, _ = load(db, start, end)
    if checker.problems(now, set(found.pairs)) or not now.pinned <= found.pairs:
        changed = Conflict(rules=[], message="The week changed while solving. Try again.")
        return ScheduleResult(
            solved=False, optimal=False, seconds=found.seconds, conflicts=[changed]
        )
    db.execute(
        delete(Assignment).where(
            Assignment.shift_id.in_([j.id for j in roster.jobs]),
            Assignment.source == Source.SOLVER,
        )
    )
    new = [
        {"shift_id": j, "volunteer_id": p, "source": Source.SOLVER}
        for j, p in sorted(found.pairs - roster.pinned)
    ]
    if new:
        db.execute(insert(Assignment), new)
    return ScheduleResult(
        solved=True,
        optimal=found.status == "OPTIMAL",
        assigned=len(found.pairs),
        seconds=round(found.seconds, 2),
    )


def fail_unfinished_jobs() -> None:
    """A job that was running when the server stopped will never finish."""
    with Session(engine()) as db:
        db.execute(
            update(ScheduleJob)
            .where(ScheduleJob.status == JobStatus.RUNNING)
            .values(status=JobStatus.FAILED)
        )
        db.commit()


class Refused(Exception):
    def __init__(self, broken: list[checker.Broken]) -> None:
        self.broken = broken


class Missing(Exception):
    pass


def assign(db: Session, shift_id: int, volunteer_id: int, from_shift_id: int | None) -> None:
    """Place someone by hand, if every hard rule about them still holds.

    Row locks make two coordinators placing the same person, or filling the same shift, take
    turns.
    """
    lock = {"with_for_update": True}
    volunteer = db.get(Volunteer, volunteer_id, **lock)  # type: ignore[arg-type]
    shift = db.get(Shift, shift_id, **lock)  # type: ignore[arg-type]
    if volunteer is None or shift is None:
        raise Missing
    roster, placed = load(db, *week_of(window(shift.during).start, timezone(db)))
    everyone = placed[Source.MANUAL] | placed[Source.SOLVER]
    theirs = {(j, p) for j, p in everyone if p == volunteer_id and j != from_shift_id}
    broken = checker.person_problems(roster, theirs | {(shift_id, volunteer_id)})
    others = sum(j == shift_id and p != volunteer_id for j, p in everyone)
    if others >= shift.needed:
        broken.append(checker.Broken("STAFFING", "That shift is already full."))
    if broken:
        db.rollback()
        raise Refused(broken)
    leaving = [s for s in (from_shift_id, shift_id) if s is not None]
    db.execute(
        delete(Assignment).where(
            Assignment.volunteer_id == volunteer_id, Assignment.shift_id.in_(leaving)
        )
    )
    db.add(Assignment(shift_id=shift_id, volunteer_id=volunteer_id, source=Source.MANUAL))
    db.commit()


def unassign(db: Session, shift_id: int, volunteer_id: int) -> bool:
    row = db.get(Assignment, (shift_id, volunteer_id))
    if row is None:
        return False
    db.delete(row)
    db.commit()
    return True
