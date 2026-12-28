"""What goes over the wire. Guests have a number and nothing else that could identify them."""

from datetime import datetime
from typing import Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from app.models import (
    AppointmentStatus,
    CertLevel,
    Complexity,
    JobStatus,
    QueueKind,
    QueuePolicy,
    Role,
    Source,
)

Language = Literal["en", "es", "vi", "zh"]
UserRole = Literal["COORDINATOR", "CHECK_IN", "PREPARER"]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class In(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Problem(Out):
    detail: str


# Sessions
class SignIn(In):
    role: UserRole
    volunteer_id: int | None = None

    @model_validator(mode="after")
    def preparer_is_someone(self) -> Self:
        if self.role == "PREPARER" and self.volunteer_id is None:
            raise ValueError("a preparer signs in as one of the volunteers")
        return self


class Me(Out):
    role: UserRole | None = None
    volunteer_id: int | None = None
    display_name: str | None = None


# Clinic
class VolunteerOut(Out):
    id: int
    display_name: str
    cert_level: CertLevel
    can_review: bool
    max_hours: float
    languages: list[str]


class StationOut(Out):
    id: int
    name: str


class ClinicOut(Out):
    loaded: bool
    demo_mode: bool
    timezone: str
    policy: QueuePolicy
    volunteers: list[VolunteerOut]
    stations: list[StationOut]


class PolicyIn(In):
    policy: QueuePolicy


# Shifts and assignments
class AssignedOut(Out):
    volunteer_id: int
    source: Source


class ShiftOut(Out):
    id: int
    start: datetime
    end: datetime
    role: Role
    min_cert: CertLevel
    needed: int
    assigned: list[AssignedOut]


class ShiftPatch(In):
    needed: int = Field(ge=0, le=20)


class AssignIn(In):
    shift_id: int
    volunteer_id: int
    from_shift_id: int | None = Field(
        default=None, description="Set to move the volunteer from this shift in one step"
    )


class RuleBroken(Out):
    rule: str
    message: str


class AssignRefused(Out):
    detail: str
    broken: list[RuleBroken]


# Appointments
class AppointmentIn(In):
    station_id: int
    start: AwareDatetime
    complexity: Complexity
    language: Language = "en"


class AppointmentPatch(In):
    station_id: int | None = None
    start: AwareDatetime | None = None
    cancel: bool = False


class AppointmentOut(Out):
    id: int
    station_id: int
    guest_label: str
    start: datetime
    end: datetime
    complexity: Complexity
    language: str
    status: AppointmentStatus
    version: int


class Slot(Out):
    station_id: int
    start: datetime
    end: datetime


class SlotTaken(Out):
    detail: str
    next_slots: list[Slot]


class Stale(Out):
    detail: str
    current: AppointmentOut


# Queue
class CheckIn(In):
    appointment_id: int | None = None
    complexity: Complexity | None = None
    language: Language = "en"

    @model_validator(mode="after")
    def one_kind(self) -> Self:
        if (self.appointment_id is None) == (self.complexity is None):
            raise ValueError("send appointment_id for a booking, or complexity for a walk-in")
        return self


class QueueEntryOut(Out):
    id: int
    guest_label: str
    kind: QueueKind
    needed_cert: CertLevel
    language: str
    arrived_at: datetime
    returned_at: datetime | None
    called_at: datetime | None
    called_by: int | None


# Solver jobs
class JobStarted(Out):
    job_id: int


class Conflict(Out):
    rules: list[str]
    message: str


class ScheduleResult(Out):
    solved: bool
    optimal: bool
    assigned: int = 0
    seconds: float
    conflicts: list[Conflict] = []


class JobOut(Out):
    id: int
    status: JobStatus
    result: ScheduleResult | None
