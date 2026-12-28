"""Checks a schedule against the hard rules, one plain loop per rule.

This is written separately from the solver on purpose. The tests use it to judge the solver, and
the app uses it to judge assignments made by hand. A new hard rule goes in both places.
"""

from dataclasses import dataclass

from app.models import Role
from app.services.roster import Job, Person, Roster, Window


@dataclass(frozen=True)
class Broken:
    rule: str
    message: str


Pairs = set[tuple[int, int]]  # (job, person)


def person_problems(roster: Roster, pairs: Pairs) -> list[Broken]:
    """Rules about each volunteer: what they may do, when, and how much."""
    jobs: dict[int, Job] = {j.id: j for j in roster.jobs}
    people: dict[int, Person] = {p.id: p for p in roster.people}
    found: list[Broken] = []
    work: dict[int, list[Job]] = {}
    for job_id, person_id in sorted(pairs):
        job, person = jobs[job_id], people[person_id]
        work.setdefault(person_id, []).append(job)
        when = roster.say(job.when)
        if person.cert.rank < job.min_cert.rank:
            found.append(
                Broken(
                    "CERTIFICATION",
                    f"{person.name} is certified to {person.cert.title()}, and {when} needs "
                    f"{job.min_cert.title()}.",
                )
            )
        if job.role is Role.REVIEWER and not person.can_review:
            found.append(Broken("REVIEWER", f"{person.name} isn't a trained reviewer."))
        if not any(window.covers(job.when) for window, _ in person.free):
            found.append(Broken("AVAILABILITY", f"{person.name} isn't available {when}."))
    for person_id, theirs in work.items():
        person = people[person_id]
        for i, first in enumerate(theirs):
            for second in theirs[i + 1 :]:
                if first.when.overlaps(second.when):
                    found.append(
                        Broken("OVERLAP", f"{person.name} already works {roster.say(first.when)}.")
                    )
        total = sum(job.when.minutes for job in theirs)
        if total > person.max_minutes:
            found.append(
                Broken(
                    "MAX_HOURS",
                    f"{person.name} would work {total / 60:g} hours, over their limit of "
                    f"{person.max_minutes / 60:g}.",
                )
            )
    return found


def shift_problems(roster: Roster, pairs: Pairs) -> list[Broken]:
    """Rules about each shift: enough people, and one reviewer wherever returns are prepared."""
    found: list[Broken] = []
    count = {job.id: sum(j == job.id for j, _ in pairs) for job in roster.jobs}
    for job in roster.jobs:
        if count[job.id] != job.needed:
            found.append(
                Broken("STAFFING", f"{roster.say(job.when)} has {count[job.id]} of {job.needed}.")
            )
    prepared: set[Window] = {j.when for j in roster.jobs if j.role is Role.PREPARER and j.needed}
    for when in prepared:
        reviewers = sum(
            count[j.id] for j in roster.jobs if j.role is Role.REVIEWER and j.when == when
        )
        if reviewers != 1:
            found.append(
                Broken("ONE_REVIEWER", f"{roster.say(when)} has {reviewers} reviewers, not 1.")
            )
    return found


def problems(roster: Roster, pairs: Pairs) -> list[Broken]:
    return person_problems(roster, pairs) + shift_problems(roster, pairs)
