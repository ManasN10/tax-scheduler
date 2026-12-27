"""The check-in queue. Two preparers can never pull the same guest.

Each preparer locks one waiting row and skips rows that others have locked. The index
`queue_one_active` stops a preparer from holding two guests.
"""

from psycopg import errors
from sqlalchemy import func, insert, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import CertLevel, Clinic, Complexity, QueueEntry, QueueKind, QueuePolicy, Volunteer
from app.services.ordering import sql_order


class AlreadyHelping(Exception):
    pass


def policy(db: Session) -> QueuePolicy:
    return db.scalar(select(Clinic.policy)) or QueuePolicy.CERT_AWARE


def active(db: Session) -> list[QueueEntry]:
    """Everyone being helped, then everyone waiting in the order they'd be called."""
    return list(
        db.scalars(
            select(QueueEntry)
            .where(QueueEntry.finished_at.is_(None))
            .order_by(text(f"called_at NULLS LAST, {sql_order(policy(db))}"))
        )
    )


def walk_in(db: Session, complexity: Complexity, language: str) -> QueueEntry:
    entry = db.scalars(
        insert(QueueEntry).returning(QueueEntry),
        [
            {
                "kind": QueueKind.WALK_IN,
                "needed_cert": complexity.needed_cert,
                "language": language,
            }
        ],
    ).one()
    db.commit()
    return entry


def call_next(db: Session, volunteer_id: int) -> QueueEntry | None:
    cert: CertLevel = db.get_one(Volunteer, volunteer_id).cert_level
    chosen = (
        select(QueueEntry.id)
        .where(QueueEntry.called_at.is_(None), QueueEntry.needed_cert <= cert)
        .order_by(text(sql_order(policy(db))))
        .limit(1)
        .with_for_update(skip_locked=True)
        .cte("chosen")
    )
    try:
        entry = db.scalar(
            update(QueueEntry)
            .where(QueueEntry.id == select(chosen.c.id).scalar_subquery())
            .values(called_at=func.now(), called_by=volunteer_id)
            .returning(QueueEntry)
        )
        db.commit()
    except IntegrityError as e:
        db.rollback()
        if isinstance(e.orig, errors.UniqueViolation):
            raise AlreadyHelping from e
        raise
    return entry


def finish(db: Session, id: int, volunteer_id: int | None) -> bool:
    """`volunteer_id` limits this to the preparer who called the guest. None allows any."""
    statement = update(QueueEntry).where(
        QueueEntry.id == id, QueueEntry.called_at.is_not(None), QueueEntry.finished_at.is_(None)
    )
    if volunteer_id is not None:
        statement = statement.where(QueueEntry.called_by == volunteer_id)
    done = db.scalar(statement.values(finished_at=func.now()).returning(QueueEntry.id))
    db.commit()
    return done is not None


def return_to_front(db: Session, id: int) -> bool:
    done = db.scalar(
        update(QueueEntry)
        .where(
            QueueEntry.id == id, QueueEntry.called_at.is_not(None), QueueEntry.finished_at.is_(None)
        )
        .values(called_at=None, called_by=None, returned_at=func.now())
        .returning(QueueEntry.id)
    )
    db.commit()
    return done is not None
