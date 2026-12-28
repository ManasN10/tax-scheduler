"""The made-up clinic. It feeds both the app's sample data and the simulator."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from functools import cache
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np
import yaml

from app.models import CertLevel, Complexity, Role

PARAMS = Path(__file__).with_name("params.yaml")
Params = dict[str, Any]


@cache
def load_params(path: Path = PARAMS) -> Params:
    params: Params = yaml.safe_load(path.read_text())
    shares = sum(wave["share"] for wave in params["walk_ins"]["waves"].values())
    if not math.isclose(shares, 1):
        raise ValueError(f"walk-in wave shares add up to {shares}, not 1")
    return params


# --- Simulated days ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Guest:
    """One person who shows up. Times are minutes after opening."""

    arrived: float
    needed_cert: CertLevel
    service: float
    booked: bool
    extra: bool = False  # only there because of overbooking
    returned: bool = False


def _returns(params: Params, rng: np.random.Generator, count: int) -> list[tuple[CertLevel, float]]:
    """A certification and a service time for each guest."""
    made = []
    for _ in range(count):
        hard = rng.random() < params["returns"]["complex_share"]
        kind = Complexity.COMPLEX if hard else Complexity.SIMPLE
        shape = params["returns"]["service_minutes"][kind.value]
        sigma2 = math.log(1 + shape["cv"] ** 2)
        minutes = rng.lognormal(math.log(shape["mean"]) - sigma2 / 2, math.sqrt(sigma2))
        made.append((kind.needed_cert, float(minutes)))
    return made


def _booked(params: Params, rng: np.random.Generator, slots: list[int], extra: bool) -> list[Guest]:
    a = params["appointments"]
    early = rng.normal(a["arrive_early_mean"], a["arrive_early_sd"], len(slots))
    shows = rng.random(len(slots)) >= a["no_show"]
    returns = _returns(params, rng, len(slots))
    return [
        # Nobody is seen before the doors open, so the wait starts then at the earliest.
        Guest(max(0.0, slot * a["slot_minutes"] - early[i]), cert, minutes, True, extra)
        for i, (slot, (cert, minutes)) in enumerate(zip(slots, returns, strict=True))
        if shows[i]
    ]


def _walk_ins(params: Params, rng: np.random.Generator) -> list[Guest]:
    w, last = params["walk_ins"], params["day"]["last_walk_in"]
    count = int(rng.poisson(w["mean"]))
    waves = list(w["waves"])
    chosen = rng.choice(waves, count, p=[w["waves"][name]["share"] for name in waves])
    times = []
    for name in chosen:
        if name == "door":
            times.append(rng.exponential(w["waves"]["door"]["mean_delay"]))
        elif name == "midday":
            times.append(rng.normal(w["waves"]["midday"]["center"], w["waves"]["midday"]["sd"]))
        else:
            times.append(rng.uniform(0, last))
    returns = _returns(params, rng, count)
    return [
        Guest(float(min(max(t, 0), last)), cert, minutes, False)
        for t, (cert, minutes) in zip(times, returns, strict=True)
    ]


def overbooked_slots(params: Params) -> list[int]:
    """Extra bookings that replace the expected no-shows, spread evenly over the day."""
    a = params["appointments"]
    booked = a["slots"] * a["per_slot"]
    extra = round(booked * a["no_show"] / (1 - a["no_show"]))
    return [int((i + 0.5) * a["slots"] / extra) for i in range(extra)]


def simulated_day(params: Params, day: int) -> tuple[list[Guest], list[Guest]]:
    """The day's guests, and the extra ones who come only if the clinic overbooks.

    Each part of a day has its own random stream, so every policy sees the same people.
    """
    streams = np.random.SeedSequence([params["seed"], day]).spawn(3)
    booked_rng, walk_in_rng, extra_rng = (np.random.default_rng(s) for s in streams)
    a = params["appointments"]
    slots = [slot for slot in range(a["slots"]) for _ in range(a["per_slot"])]
    guests = _booked(params, booked_rng, slots, extra=False) + _walk_ins(params, walk_in_rng)
    return guests, _booked(params, extra_rng, overbooked_slots(params), extra=True)


# --- The sample clinic in the app -------------------------------------------------------------

BASIC, ADVANCED = CertLevel.BASIC, CertLevel.ADVANCED

# Volunteers are named after trees, so nobody can take them for real people.
VOLUNTEERS: list[tuple[str, CertLevel, bool, int, list[str]]] = [
    ("Alder", ADVANCED, True, 11, ["en", "es"]),
    ("Aspen", ADVANCED, True, 8, ["en"]),
    ("Birch", ADVANCED, True, 8, ["en", "vi"]),
    ("Cedar", ADVANCED, False, 8, ["en"]),
    ("Cypress", ADVANCED, False, 7, ["en", "es"]),
    ("Elm", BASIC, False, 8, ["en"]),
    ("Hazel", BASIC, False, 8, ["en", "es"]),
    ("Juniper", BASIC, False, 7, ["en", "zh"]),
    ("Linden", BASIC, False, 8, ["en"]),
    ("Maple", BASIC, False, 11, ["en", "vi"]),
    ("Olive", BASIC, False, 6, ["en", "es"]),
    ("Rowan", BASIC, False, 8, ["en"]),
    ("Spruce", BASIC, False, 8, ["en"]),
    ("Willow", BASIC, False, 4, ["en", "zh"]),
]
# Day of the week, start, end, then seats: greeters, Basic and Advanced preparers.
OPEN: list[tuple[int, time, time, tuple[int, int, int]]] = [
    (1, time(17), time(20), (1, 2, 1)),
    (3, time(17), time(20), (1, 2, 1)),
    (5, time(9), time(13), (2, 3, 2)),
    (5, time(13), time(17), (1, 2, 1)),
]
STATIONS = ["Table 1", "Table 2", "Table 3"]


@dataclass
class SampleClinic:
    """Rows for each table, ready to insert."""

    timezone: str
    volunteers: list[dict[str, Any]]
    availability: list[dict[str, Any]]
    shifts: list[dict[str, Any]]
    stations: list[dict[str, Any]]
    appointments: list[dict[str, Any]]
    queue: list[dict[str, Any]]


def sample_clinic(today: datetime | None = None) -> SampleClinic:
    """This week's clinic, or next week's on a Sunday. The same week always looks the same."""
    params = load_params()
    zone = ZoneInfo(params["timezone"])
    now = today or datetime.now(UTC)
    local = now.astimezone(zone).date()
    monday = local - timedelta(days=local.weekday())
    if local.weekday() == 6:
        monday += timedelta(days=7)
    rng = np.random.default_rng([params["seed"], monday.toordinal()])

    def at(day: date, clock: time) -> datetime:
        return datetime.combine(day, clock, zone)

    blocks = [(monday + timedelta(days=d), s, e, seats) for d, s, e, seats in OPEN]
    volunteers, availability = [], []
    for i, (name, cert, review, hours, languages) in enumerate(VOLUNTEERS, 1):
        volunteers.append(
            {
                "id": i,
                "display_name": name,
                "cert_level": cert,
                "can_review": review,
                "max_hours": hours,
                "languages": languages,
            }
        )
        for n, (day, start, end, _) in enumerate(blocks):
            if (i + n) % 5:  # everyone misses about one block in five
                availability.append(
                    {
                        "volunteer_id": i,
                        "start": at(day, start),
                        "end": at(day, end),
                        "preference": int(rng.integers(0, 4)),
                    }
                )

    shifts = []
    for day, start, end, (greeters, basic, advanced) in blocks:
        for role, cert, needed in (
            (Role.GREETER, BASIC, greeters),
            (Role.PREPARER, BASIC, basic),
            (Role.PREPARER, ADVANCED, advanced),
            (Role.REVIEWER, ADVANCED, 1),
        ):
            shifts.append(
                {
                    "start": at(day, start),
                    "end": at(day, end),
                    "role": role,
                    "min_cert": cert,
                    "needed": needed,
                }
            )

    appointments = []
    for day, start, end, _ in blocks:
        for station in range(1, len(STATIONS) + 1):
            when = at(day, start)
            while when < at(day, end):
                hard = rng.random() < params["returns"]["complex_share"]
                length = timedelta(minutes=60 if hard else 30)
                if rng.random() < 0.45 and when + length <= at(day, end):
                    appointments.append(
                        {
                            "station_id": station,
                            "start": when,
                            "end": when + length,
                            "complexity": Complexity.COMPLEX if hard else Complexity.SIMPLE,
                            "language": str(rng.choice(["en", "en", "en", "es", "vi", "zh"])),
                        }
                    )
                when += length if hard else timedelta(minutes=30)

    queue = [
        {
            "needed_cert": cert,
            "language": language,
            "arrived_at": now - timedelta(minutes=minutes),
        }
        for minutes, cert, language in (
            (34, BASIC, "en"),
            (27, BASIC, "es"),
            (21, ADVANCED, "en"),
            (12, BASIC, "en"),
            (5, ADVANCED, "vi"),
        )
    ]
    stations = [{"id": i, "name": name} for i, name in enumerate(STATIONS, 1)]
    return SampleClinic(
        params["timezone"], volunteers, availability, shifts, stations, appointments, queue
    )
