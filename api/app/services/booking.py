"""Booking. The database decides whether a slot is free; this code never checks first.

The rule is `appointment_no_overlap` in the first migration. A booking is a single INSERT
with ON CONFLICT DO NOTHING: Postgres either writes the row or reports that it could not.
"""

from datetime import datetime, timedelta

from psycopg import errors
from sqlalchemy import insert, select, text, update
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.models import Appointment, AppointmentStatus, Complexity, QueueEntry, QueueKind
from app.schemas import AppointmentIn, AppointmentOut, AppointmentPatch, Slot

LENGTH = {Complexity.SIMPLE: timedelta(minutes=30), Complexity.COMPLEX: timedelta(minutes=60)}

OPEN_SLOTS = text("""
    SELECT station.id AS station_id, slot.start, slot.start + :length AS "end"
    FROM (SELECT DISTINCT during FROM shift WHERE role = 'PREPARER') AS block
    CROSS JOIN LATERAL generate_series(
        lower(block.during), upper(block.during) - :length, interval '30 minutes'
    ) AS slot(start)
    CROSS JOIN station
    WHERE slot.start >= :after
      AND NOT EXISTS (
        SELECT 1 FROM appointment AS a
        WHERE a.station_id = station.id AND a.status <> 'CANCELLED'
          AND a.during && tstzrange(slot.start, slot.start + :length)
      )
    ORDER BY slot.start, station.id
    LIMIT :count
""")

INSIDE_HOURS = text("""
    SELECT EXISTS (
        SELECT 1 FROM shift WHERE role = 'PREPARER' AND during @> CAST(:slot AS tstzrange)
    )
""")


class OutsideHours(Exception):
    pass


class SlotIsTaken(Exception):
    pass


class StaleVersion(Exception):
    def __init__(self, current: Appointment) -> None:
        self.current = current


class NotOpen(Exception):
    """The appointment is missing, cancelled or already checked in."""


def to_out(a: Appointment) -> AppointmentOut:
    return AppointmentOut.model_validate(
        {
            **{f: getattr(a, f) for f in AppointmentOut.model_fields if f not in ("start", "end")},
            "start": a.during.lower,
            "end": a.during.upper,
        }
    )


def open_slots(db: Session, after: datetime, complexity: Complexity, count: int = 3) -> list[Slot]:
    args = {"after": after, "length": LENGTH[complexity], "count": count}
    return [Slot.model_validate(row) for row in db.execute(OPEN_SLOTS, args)]


def _slot(db: Session, start: datetime, complexity: Complexity) -> Range[datetime]:
    slot = Range(start, start + LENGTH[complexity])
    if not db.scalar(INSIDE_HOURS, {"slot": f"[{slot.lower},{slot.upper})"}):
        raise OutsideHours
    return slot


def book(db: Session, wanted: AppointmentIn) -> Appointment:
    slot = _slot(db, wanted.start, wanted.complexity)
    booked: Appointment | None = db.scalar(
        pg_insert(Appointment)
        .values(
            station_id=wanted.station_id,
            during=slot,
            complexity=wanted.complexity,
            language=wanted.language,
        )
        .on_conflict_do_nothing()
        .returning(Appointment)
    )
    db.commit()
    if booked is None:
        raise SlotIsTaken
    return booked


def change(db: Session, id: int, version: int, patch: AppointmentPatch) -> Appointment:
    """Move or cancel, but only if nobody changed the appointment since `version`."""
    now = db.get(Appointment, id)
    if now is None:
        raise NotOpen
    values: dict[str, object] = {"version": Appointment.version + 1}
    if patch.cancel:
        values["status"] = AppointmentStatus.CANCELLED
    else:
        start = patch.start or now.during.lower
        assert start is not None
        values["during"] = _slot(db, start, now.complexity)
        values["station_id"] = patch.station_id or now.station_id
    db.rollback()
    statement = (
        update(Appointment)
        .where(
            Appointment.id == id,
            Appointment.version == version,
            Appointment.status == AppointmentStatus.BOOKED,
        )
        .values(values)
        .returning(Appointment)
        .execution_options(populate_existing=True)
    )
    try:
        changed = db.scalar(statement)
        db.commit()
    except DBAPIError as e:
        db.rollback()
        # Two moves into one slot can wait on each other. Postgres ends one as a deadlock.
        if isinstance(e.orig, errors.ExclusionViolation | errors.DeadlockDetected):
            raise SlotIsTaken from e
        raise
    if changed is None:
        current = db.get(Appointment, id, populate_existing=True)
        if current is None or current.status is not AppointmentStatus.BOOKED:
            raise NotOpen
        raise StaleVersion(current)
    return changed


def get(db: Session, id: int) -> AppointmentOut:
    return to_out(db.get_one(Appointment, id, populate_existing=True))


def check_in(db: Session, appointment_id: int) -> QueueEntry:
    """Mark a booking as arrived and put the guest in the queue, in one transaction."""
    a = db.scalar(
        update(Appointment)
        .where(Appointment.id == appointment_id, Appointment.status == AppointmentStatus.BOOKED)
        .values(status=AppointmentStatus.CHECKED_IN, version=Appointment.version + 1)
        .returning(Appointment)
    )
    if a is None:
        db.rollback()
        raise NotOpen
    entry = db.scalars(
        insert(QueueEntry).returning(QueueEntry),
        [
            {
                "appointment_id": a.id,
                "guest_label": a.guest_label,
                "kind": QueueKind.APPOINTMENT,
                "needed_cert": a.complexity.needed_cert,
                "language": a.language,
            }
        ],
    ).one()
    db.commit()
    return entry


def between(db: Session, start: datetime, end: datetime) -> list[Appointment]:
    return list(
        db.scalars(
            select(Appointment)
            .where(Appointment.during.op("&&")(Range(start, end)))
            .order_by(text("lower(during)"), Appointment.station_id)
        )
    )
