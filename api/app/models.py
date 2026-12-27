"""Table mappings. The rules themselves are in api/migrations."""

import enum
from datetime import datetime
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy import ARRAY, TIMESTAMP, Enum, FetchedValue, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, TSTZRANGE, Range
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class CertLevel(enum.StrEnum):
    BASIC = "BASIC"
    ADVANCED = "ADVANCED"

    @property
    def rank(self) -> int:
        return list(CertLevel).index(self)


class Complexity(enum.StrEnum):
    SIMPLE = "SIMPLE"
    COMPLEX = "COMPLEX"

    @property
    def needed_cert(self) -> CertLevel:
        return CertLevel.ADVANCED if self is Complexity.COMPLEX else CertLevel.BASIC


class Role(enum.StrEnum):
    GREETER = "GREETER"
    PREPARER = "PREPARER"
    REVIEWER = "REVIEWER"


class AppointmentStatus(enum.StrEnum):
    BOOKED = "BOOKED"
    CHECKED_IN = "CHECKED_IN"
    CANCELLED = "CANCELLED"


class QueueKind(enum.StrEnum):
    APPOINTMENT = "APPOINTMENT"
    WALK_IN = "WALK_IN"


class QueuePolicy(enum.StrEnum):
    FIRST_COME = "FIRST_COME"
    CERT_AWARE = "CERT_AWARE"


class Source(enum.StrEnum):
    SOLVER = "SOLVER"
    MANUAL = "MANUAL"


class JobStatus(enum.StrEnum):
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"


def pg_enum(cls: type[enum.StrEnum], name: str) -> Enum:
    return Enum(cls, name=name, create_type=False)


CERT = pg_enum(CertLevel, "cert_level")
COMPLEXITY = pg_enum(Complexity, "complexity")


class Base(DeclarativeBase):
    type_annotation_map: ClassVar[dict[Any, Any]] = {
        datetime: TIMESTAMP(timezone=True),
        Range[datetime]: TSTZRANGE,
        list[str]: ARRAY(Text),
        dict[str, Any]: JSONB,
        CertLevel: CERT,
        Complexity: COMPLEXITY,
        Role: pg_enum(Role, "shift_role"),
        AppointmentStatus: pg_enum(AppointmentStatus, "appointment_status"),
        QueueKind: pg_enum(QueueKind, "queue_kind"),
        QueuePolicy: pg_enum(QueuePolicy, "queue_policy"),
        Source: pg_enum(Source, "assignment_source"),
        JobStatus: pg_enum(JobStatus, "job_status"),
    }


class Clinic(Base):
    __tablename__ = "clinic"
    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    timezone: Mapped[str]
    policy: Mapped[QueuePolicy] = mapped_column(default=QueuePolicy.CERT_AWARE)


class Volunteer(Base):
    __tablename__ = "volunteer"
    id: Mapped[int] = mapped_column(primary_key=True)
    display_name: Mapped[str]
    cert_level: Mapped[CertLevel]
    can_review: Mapped[bool]
    max_hours: Mapped[Decimal]
    languages: Mapped[list[str]]


class Availability(Base):
    __tablename__ = "availability"
    id: Mapped[int] = mapped_column(primary_key=True)
    volunteer_id: Mapped[int] = mapped_column(ForeignKey("volunteer.id"))
    during: Mapped[Range[datetime]]
    preference: Mapped[int]


class Shift(Base):
    __tablename__ = "shift"
    id: Mapped[int] = mapped_column(primary_key=True)
    during: Mapped[Range[datetime]]
    role: Mapped[Role]
    min_cert: Mapped[CertLevel]
    needed: Mapped[int]


class Assignment(Base):
    __tablename__ = "assignment"
    shift_id: Mapped[int] = mapped_column(ForeignKey("shift.id"), primary_key=True)
    volunteer_id: Mapped[int] = mapped_column(ForeignKey("volunteer.id"), primary_key=True)
    source: Mapped[Source]


class Station(Base):
    __tablename__ = "station"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class Appointment(Base):
    __tablename__ = "appointment"
    id: Mapped[int] = mapped_column(primary_key=True)
    station_id: Mapped[int] = mapped_column(ForeignKey("station.id"))
    guest_label: Mapped[str] = mapped_column(server_default=FetchedValue())
    during: Mapped[Range[datetime]]
    complexity: Mapped[Complexity]
    language: Mapped[str]
    status: Mapped[AppointmentStatus] = mapped_column(server_default=FetchedValue())
    version: Mapped[int] = mapped_column(server_default=FetchedValue())


class QueueEntry(Base):
    __tablename__ = "queue_entry"
    id: Mapped[int] = mapped_column(primary_key=True)
    appointment_id: Mapped[int | None] = mapped_column(ForeignKey("appointment.id"))
    guest_label: Mapped[str] = mapped_column(server_default=FetchedValue())
    kind: Mapped[QueueKind]
    needed_cert: Mapped[CertLevel]
    language: Mapped[str]
    arrived_at: Mapped[datetime] = mapped_column(server_default=FetchedValue())
    returned_at: Mapped[datetime | None]
    called_at: Mapped[datetime | None]
    called_by: Mapped[int | None] = mapped_column(ForeignKey("volunteer.id"))
    finished_at: Mapped[datetime | None]


class ScheduleJob(Base):
    __tablename__ = "schedule_job"
    id: Mapped[int] = mapped_column(primary_key=True)
    status: Mapped[JobStatus] = mapped_column(server_default=FetchedValue())
    created_at: Mapped[datetime] = mapped_column(server_default=FetchedValue())
    result: Mapped[dict[str, Any] | None]
