"""Who goes next, written once and used by both the live queue and the simulator.

A policy is a list of steps. Each step has an SQL form for Postgres and a Python form for the
simulator. To add a policy, add a line to POLICIES.
"""

from collections.abc import Callable
from typing import Any, Protocol

from app.models import CertLevel, QueuePolicy


class Waiting(Protocol):
    @property
    def returned(self) -> bool: ...
    @property
    def needed_cert(self) -> CertLevel: ...
    @property
    def arrived(self) -> float: ...


STEPS: dict[str, tuple[str, Callable[[Waiting], Any]]] = {
    # Someone whose preparer had to stop goes back to the front.
    "returned": ("(returned_at IS NULL)", lambda g: not g.returned),
    # Preparers only see guests they are certified for, so for a Basic preparer this changes
    # nothing. An Advanced preparer takes complex returns before simple ones.
    "hardest": ("needed_cert DESC", lambda g: -g.needed_cert.rank),
    "arrived": ("arrived_at, id", lambda g: g.arrived),
}

POLICIES = {
    QueuePolicy.FIRST_COME: ("returned", "arrived"),
    QueuePolicy.CERT_AWARE: ("returned", "hardest", "arrived"),
}


def sql_order(policy: QueuePolicy) -> str:
    return ", ".join(STEPS[step][0] for step in POLICIES[policy])


def sort_key(policy: QueuePolicy, guest: Waiting) -> tuple[Any, ...]:
    return tuple(STEPS[step][1](guest) for step in POLICIES[policy])
