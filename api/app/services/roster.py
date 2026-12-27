"""Plain data shared by the solver, the checker and the clinic generator."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from app.models import CertLevel, Role


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime

    def overlaps(self, other: Window) -> bool:
        return self.start < other.end and other.start < self.end

    def covers(self, other: Window) -> bool:
        return self.start <= other.start and other.end <= self.end

    @property
    def minutes(self) -> int:
        return round((self.end - self.start).total_seconds() / 60)


@dataclass(frozen=True)
class Person:
    id: int
    name: str
    cert: CertLevel
    can_review: bool
    max_minutes: int
    languages: tuple[str, ...] = ("en",)
    free: tuple[tuple[Window, int], ...] = ()  # when, and how much they'd like it (0 to 3)


@dataclass(frozen=True)
class Job:
    """One shift: a time, a role, and how many people it needs."""

    id: int
    when: Window
    role: Role
    min_cert: CertLevel
    needed: int


@dataclass(frozen=True)
class Roster:
    people: tuple[Person, ...]
    jobs: tuple[Job, ...]
    timezone: str = "America/New_York"
    pinned: frozenset[tuple[int, int]] = field(default_factory=frozenset)  # (job, person)

    def say(self, when: Window) -> str:
        """Saturday 9 to 1"""
        zone = ZoneInfo(self.timezone)
        start, end = when.start.astimezone(zone), when.end.astimezone(zone)
        return f"{start:%A} {_clock(start)} to {_clock(end)}"


def _clock(t: datetime) -> str:
    hour = t.hour % 12 or 12
    return f"{hour}:{t.minute:02}" if t.minute else str(hour)
