"""Says why no schedule exists.

It solves again with every hard rule allowed to bend at a large penalty. The rules that had to
bend are the ones in conflict, and they become plain sentences.
"""

from collections import defaultdict
from dataclasses import dataclass
from itertools import combinations

from ortools.sat.python import cp_model

from app.models import Role
from app.services.roster import Job, Person, Roster, Window
from app.services.solver import preference, run

# Bending one rule for one person costs less than leaving a seat empty, so the answer names the
# specific rule in the way. A seat stays empty only when nobody is one rule away from filling it.
PENALTY = {
    "MAX_HOURS": 100,
    "CERTIFICATION": 110,
    "REVIEWER": 115,
    "AVAILABILITY": 120,
    "STAFFING": 150,
    "OVERLAP": 200,
    "ONE_REVIEWER": 300,
}
MUCH = 1000  # keeps the penalties far above the per-minute tie-breaker


@dataclass(frozen=True)
class Conflict:
    rules: tuple[str, ...]
    message: str


def rules_against(person: Person, job: Job) -> list[str]:
    """Rules that one assignment breaks by itself."""
    found = []
    if person.cert.rank < job.min_cert.rank:
        found.append("CERTIFICATION")
    if job.role is Role.REVIEWER and not person.can_review:
        found.append("REVIEWER")
    if preference(person, job) is None:
        found.append("AVAILABILITY")
    return found


def seat(job: Job, count: int = 1) -> str:
    """one more Advanced preparer"""
    number = {1: "one", 2: "two", 3: "three", 4: "four"}.get(count, str(count))
    cert = f"{job.min_cert.title()} " if job.role is Role.PREPARER else ""
    return f"{number} more {cert}{job.role.lower()}{'s' if count > 1 else ''}"


def explain(roster: Roster, seconds: float = 10.0, workers: int | None = None) -> list[Conflict]:
    model = cp_model.CpModel()
    x = {
        (j.id, p.id): model.new_bool_var(f"{p.name} on {j.id}")
        for j in roster.jobs
        for p in roster.people
    }
    for pin in roster.pinned:
        model.add(x[pin] == 1)
    cost = [
        PENALTY[rule] * MUCH * x[j.id, p.id]
        for j in roster.jobs
        for p in roster.people
        for rule in rules_against(p, j)
    ]

    empty, extra = {}, {}
    for j in roster.jobs:
        empty[j.id] = model.new_int_var(0, j.needed, "empty seats")
        extra[j.id] = model.new_int_var(0, len(roster.people), "extra people")
        filled = sum(x[j.id, p.id] for p in roster.people)
        model.add(filled + empty[j.id] - extra[j.id] == j.needed)
        cost.append(PENALTY["STAFFING"] * MUCH * (empty[j.id] + extra[j.id]))

    reviewer_gap: dict[Window, cp_model.IntVar] = {}
    for when in {j.when for j in roster.jobs if j.role is Role.PREPARER and j.needed}:
        reviewing = [j for j in roster.jobs if j.role is Role.REVIEWER and j.when == when]
        # An empty reviewer seat is already counted above. This is about how many seats exist.
        planned = sum(j.needed for j in reviewing)
        reviewer_gap[when] = model.new_int_var(0, 100, "reviewer seats off")
        model.add(reviewer_gap[when] == abs(planned - 1))
        cost.append(PENALTY["ONE_REVIEWER"] * MUCH * reviewer_gap[when])

    overtime = {}
    for p in roster.people:
        worked = sum(j.when.minutes * x[j.id, p.id] for j in roster.jobs)
        minutes_over = model.new_int_var(0, 100_000, "minutes over")
        overtime[p.id] = model.new_bool_var("over the limit")
        model.add(worked <= p.max_minutes + minutes_over)
        model.add(minutes_over <= 100_000 * overtime[p.id])
        cost += [PENALTY["MAX_HOURS"] * MUCH * overtime[p.id], minutes_over]
        for a, b in combinations(roster.jobs, 2):
            if a.when.overlaps(b.when):
                both = model.new_bool_var("two places at once")
                model.add(x[a.id, p.id] + x[b.id, p.id] <= 1 + both)
                cost.append(PENALTY["OVERLAP"] * MUCH * both)
    model.minimize(sum(cost))

    solver, status = run(model, seconds, workers)
    if status not in ("OPTIMAL", "FEASIBLE"):
        return [Conflict((), "There's no schedule that follows every rule.")]
    chosen = {pair for pair, var in x.items() if solver.value(var)}
    return _sentences(
        roster,
        chosen,
        empty={j: solver.value(v) for j, v in empty.items() if solver.value(v)},
        extra={j: solver.value(v) for j, v in extra.items() if solver.value(v)},
        gaps=[when for when, v in reviewer_gap.items() if solver.value(v)],
        overtime=[p for p, v in overtime.items() if solver.value(v)],
    )


def _sentences(
    roster: Roster,
    chosen: set[tuple[int, int]],
    empty: dict[int, int],
    extra: dict[int, int],
    gaps: list[Window],
    overtime: list[int],
) -> list[Conflict]:
    jobs = {j.id: j for j in roster.jobs}
    people = {p.id: p for p in roster.people}
    work: dict[int, list[Job]] = defaultdict(list)
    for job_id, person_id in chosen:
        work[person_id].append(jobs[job_id])
    found: list[tuple[Window | None, Conflict]] = []

    for when in gaps:
        seats = sum(j.needed for j in jobs.values() if j.role is Role.REVIEWER and j.when == when)
        has = "has no reviewer shift" if seats == 0 else f"asks for {seats} reviewers"
        text = f"{roster.say(when)} {has}. Every preparing shift needs exactly one."
        found.append((when, Conflict(("ONE_REVIEWER",), text)))

    for job_id, person_id in chosen:
        job, person = jobs[job_id], people[person_id]
        rules = rules_against(person, job)
        if not rules:
            continue
        because = {
            "CERTIFICATION": f"is only certified to {person.cert.title()}",
            "REVIEWER": "isn't a trained reviewer",
            "AVAILABILITY": "isn't available then",
        }
        why = " and ".join(because[rule] for rule in rules)
        lead = f"{roster.say(job.when)} needs {seat(job)}."
        if (job_id, person_id) in roster.pinned:
            lead = f"{person.name} was placed by hand on {roster.say(job.when)}."
            text = f"{lead} {person.name} {why}."
        else:
            text = f"{lead} The closest fit, {person.name}, {why}."
        found.append((job.when, Conflict(tuple(rules), text)))

    for job_id, count in empty.items():
        job = jobs[job_id]
        rules, reasons = _why_empty(roster, job, work)
        text = f"{roster.say(job.when)} needs {seat(job, count)}. {reasons}"
        found.append((job.when, Conflict(("STAFFING", *rules), text)))

    for job_id, count in extra.items():
        job = jobs[job_id]
        text = (
            f"{roster.say(job.when)} has {count} too many people placed by hand as "
            f"{job.role.lower()}."
        )
        found.append((job.when, Conflict(("STAFFING",), text)))

    for person_id in overtime:
        person = people[person_id]
        total = sum(j.when.minutes for j in work[person_id]) / 60
        text = (
            f"There aren't enough volunteer hours. {person.name} would have to work {total:g} "
            f"hours, over their limit of {person.max_minutes / 60:g}."
        )
        found.append((None, Conflict(("MAX_HOURS",), text)))

    for person_id, theirs in work.items():
        for a, b in combinations(theirs, 2):
            if a.when.overlaps(b.when):
                text = (
                    f"{people[person_id].name} would have to be in two places at once: "
                    f"{roster.say(a.when)} and {roster.say(b.when)}."
                )
                found.append((a.when, Conflict(("OVERLAP",), text)))

    found.sort(key=lambda item: (item[0] is None, item[0].start.timestamp() if item[0] else 0))
    return [conflict for _, conflict in found]


def _why_empty(roster: Roster, job: Job, work: dict[int, list[Job]]) -> tuple[list[str], str]:
    """Counts what keeps each volunteer who isn't on this shift from taking the seat."""
    blocked: dict[str, int] = defaultdict(int)
    for person in roster.people:
        theirs = work[person.id]
        if job in theirs:
            continue
        rules = rules_against(person, job)
        if any(job.when.overlaps(other.when) for other in theirs):
            rules.append("OVERLAP")
        if sum(j.when.minutes for j in theirs) + job.when.minutes > person.max_minutes:
            rules.append("MAX_HOURS")
        for rule in rules:
            blocked[rule] += 1
    if not blocked:
        return [], "Every volunteer is already on that shift."
    say = {
        "CERTIFICATION": "{} not certified for it",
        "REVIEWER": "{} not trained to review",
        "AVAILABILITY": "{} not available",
        "OVERLAP": "{} already working then",
        "MAX_HOURS": "{} out of hours",
    }
    rules = sorted(blocked, key=lambda rule: -blocked[rule])
    listed = ", ".join(say[rule].format(blocked[rule]) for rule in rules)
    return rules, f"Of the other volunteers: {listed}."
