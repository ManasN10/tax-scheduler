"""Replaces everything with the sample clinic. Only runs when DEMO_MODE is on."""

import asyncio
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import insert, text
from sqlalchemy.dialects.postgresql import Range
from sqlalchemy.orm import Session

from app.db import engine
from app.models import (
    Appointment,
    Availability,
    Base,
    Clinic,
    QueueEntry,
    QueueKind,
    Shift,
    Station,
    Volunteer,
)
from app.services.schedule import timezone
from sim.generate import sample_clinic

log = logging.getLogger(__name__)
RESET_HOUR = 3  # in the clinic's time zone


def _with_range(row: dict[str, object]) -> dict[str, object]:
    rest = {k: v for k, v in row.items() if k not in ("start", "end")}
    return {**rest, "during": Range(row["start"], row["end"])}


def load_sample(db: Session) -> None:
    sample = sample_clinic()
    # Two visitors pressing the button together take turns.
    db.execute(text("SELECT pg_advisory_xact_lock(21)"))
    tables = ", ".join(Base.metadata.tables)
    db.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))
    db.execute(text("ALTER SEQUENCE guest_number RESTART"))
    db.add(Clinic(id=1, timezone=sample.timezone))
    db.flush()
    db.execute(insert(Volunteer), sample.volunteers)
    db.execute(insert(Availability), [_with_range(r) for r in sample.availability])
    db.execute(insert(Station), sample.stations)
    db.execute(insert(Shift), [_with_range(r) for r in sample.shifts])
    db.execute(insert(Appointment), [_with_range(r) for r in sample.appointments])
    db.execute(insert(QueueEntry), [{"kind": QueueKind.WALK_IN, **r} for r in sample.queue])
    # Ids were given above, so the next volunteer or table must start after them.
    for table in ("volunteer", "station"):
        db.execute(
            text(f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), max(id)) FROM {table}")
        )
    db.commit()


def seconds_until_reset(now: datetime) -> float:
    reset = now.replace(hour=RESET_HOUR, minute=0, second=0, microsecond=0)
    if reset <= now:
        reset += timedelta(days=1)
    return reset.timestamp() - now.timestamp()


def _reset_if_loaded() -> None:
    with Session(engine()) as db:
        if db.get(Clinic, 1):
            load_sample(db)
            log.info("Nightly reset done")


def _zone() -> ZoneInfo:
    with Session(engine()) as db:
        return ZoneInfo(timezone(db))


async def reset_every_night() -> None:
    while True:
        zone = await asyncio.to_thread(_zone)
        await asyncio.sleep(seconds_until_reset(datetime.now(zone)))
        try:
            await asyncio.to_thread(_reset_if_loaded)
        except Exception:
            log.exception("Nightly reset failed")
