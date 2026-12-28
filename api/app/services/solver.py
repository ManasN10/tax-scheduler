"""Builds the volunteer schedule with CP-SAT: one yes/no variable per volunteer and shift."""

import os
from dataclasses import dataclass
from itertools import combinations

from ortools.sat.python import cp_model

from app.models import Role
from app.services.roster import Job, Person, Roster

TIME_LIMIT = 20.0

# What the schedule aims for once every hard rule holds, in points.
LIKES_IT = 4  # per step of preference, 0 to 3
LANGUAGE_COVERED = 10  # per language and shift time
UNEVEN_HOUR = 2  # per hour between the busiest and least busy volunteer


@dataclass(frozen=True)
class Solution:
    status: str  # OPTIMAL, FEASIBLE, INFEASIBLE or OUT_OF_TIME
    pairs: frozenset[tuple[int, int]]  # (job, person)
    seconds: float


def run(
    model: cp_model.CpModel, seconds: float, workers: int | None = None
) -> tuple[cp_model.CpSolver, str]:
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_workers = workers or min(8, os.cpu_count() or 1)
    solver.parameters.random_seed = 21
    status: str = solver.status_name(solver.solve(model))
    return solver, status


def preference(person: Person, job: Job) -> int | None:
    """How much they'd like this shift, or None when they aren't available for all of it."""
    likes = [like for window, like in person.free if window.covers(job.when)]
    return max(likes, default=None)


def may_work(person: Person, job: Job) -> bool:
    return (
        person.cert.rank >= job.min_cert.rank
        and (job.role is not Role.REVIEWER or person.can_review)
        and preference(person, job) is not None
    )


def solve(roster: Roster, seconds: float = TIME_LIMIT, workers: int | None = None) -> Solution:
    model = cp_model.CpModel()
    x = {
        (j.id, p.id): model.new_bool_var(f"{p.name} on {j.id}")
        for j in roster.jobs
        for p in roster.people
        if may_work(p, j)
    }
    if not roster.pinned <= x.keys():  # someone placed by hand no longer fits
        return Solution("INFEASIBLE", frozenset(), 0.0)
    for pin in roster.pinned:
        model.add(x[pin] == 1)

    for j in roster.jobs:
        model.add(sum(x[j.id, p.id] for p in roster.people if (j.id, p.id) in x) == j.needed)
    for when in {j.when for j in roster.jobs if j.role is Role.PREPARER and j.needed}:
        reviewing = [j.id for j in roster.jobs if j.role is Role.REVIEWER and j.when == when]
        model.add(sum(var for (job, _), var in x.items() if job in reviewing) == 1)

    minutes = {}
    for p in roster.people:
        theirs = [j for j in roster.jobs if (j.id, p.id) in x]
        for a, b in combinations(theirs, 2):
            if a.when.overlaps(b.when):
                model.add_at_most_one(x[a.id, p.id], x[b.id, p.id])
        minutes[p.id] = sum(j.when.minutes * x[j.id, p.id] for j in theirs)
        if theirs:
            model.add(minutes[p.id] <= p.max_minutes)

    points = [
        LIKES_IT * (preference(p, j) or 0) * 60 * x[j.id, p.id]
        for j in roster.jobs
        for p in roster.people
        if (j.id, p.id) in x
    ]
    whole_week = sum(j.when.minutes for j in roster.jobs)
    busiest = model.new_int_var(0, whole_week, "busiest")
    idlest = model.new_int_var(0, whole_week, "idlest")
    for p in roster.people:
        if any(person == p.id for _, person in x):
            model.add(busiest >= minutes[p.id])
            model.add(idlest <= minutes[p.id])
    points.append(-UNEVEN_HOUR * (busiest - idlest))
    languages = sorted({lang for p in roster.people for lang in p.languages if lang != "en"})
    for when in {j.when for j in roster.jobs}:
        for lang in languages:
            speakers = [
                x[j.id, p.id]
                for j in roster.jobs
                for p in roster.people
                if j.when == when and lang in p.languages and (j.id, p.id) in x
            ]
            covered = model.new_bool_var(f"{lang} covered")
            model.add(covered <= sum(speakers))
            points.append(LANGUAGE_COVERED * 60 * covered)
    model.maximize(sum(points))

    solver, status = run(model, seconds, workers)
    if status not in ("OPTIMAL", "FEASIBLE"):
        name = "INFEASIBLE" if status == "INFEASIBLE" else "OUT_OF_TIME"
        return Solution(name, frozenset(), solver.wall_time)
    chosen = frozenset(pair for pair, var in x.items() if solver.value(var))
    return Solution(status, chosen, solver.wall_time)
