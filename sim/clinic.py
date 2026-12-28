"""One simulated clinic day: guests arrive, wait, and see a preparer who is certified for them."""

from __future__ import annotations

from collections.abc import Generator, Sequence
from dataclasses import dataclass, field
from typing import Any

import simpy

from app.models import CertLevel, QueuePolicy
from app.services.ordering import sort_key
from sim.generate import Guest


@dataclass
class Preparer:
    cert: CertLevel
    free_since: float = 0.0
    busy: float = 0.0


@dataclass
class DayResult:
    guests: list[Guest] = field(default_factory=list)  # in the order they were called
    waits: list[float] = field(default_factory=list)
    busy: list[float] = field(default_factory=list)  # minutes with guests, per preparer
    finished: float = 0.0  # when the last guest left


def run_day(guests: Sequence[Guest], crew: Sequence[CertLevel], policy: QueuePolicy) -> DayResult:
    env = simpy.Environment()
    waiting: list[Guest] = []
    preparers = [Preparer(cert) for cert in crew]
    free = list(preparers)
    result = DayResult()

    def call_guests() -> None:
        """Every free preparer asks for the next guest, starting with whoever was free longest."""
        for preparer in sorted(free, key=lambda p: p.free_since):
            fits = [g for g in waiting if g.needed_cert.rank <= preparer.cert.rank]
            if fits:
                guest = min(fits, key=lambda g: sort_key(policy, g))
                waiting.remove(guest)
                free.remove(preparer)
                env.process(serve(preparer, guest))

    def serve(preparer: Preparer, guest: Guest) -> Generator[Any, Any]:
        result.guests.append(guest)
        result.waits.append(env.now - guest.arrived)
        yield env.timeout(guest.service)
        preparer.busy += guest.service
        preparer.free_since = env.now
        result.finished = env.now
        free.append(preparer)
        call_guests()

    def arrivals() -> Generator[Any, Any]:
        for guest in sorted(guests, key=lambda g: g.arrived):
            yield env.timeout(guest.arrived - env.now)
            waiting.append(guest)
            call_guests()

    env.process(arrivals())
    env.run()
    result.busy = [p.busy for p in preparers]
    return result
