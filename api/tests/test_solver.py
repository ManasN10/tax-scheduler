"""AC2 and AC3. The solver is judged by checker.py, which shares no code with it."""

import random
from datetime import UTC, datetime, timedelta
from functools import cache
from itertools import combinations

import pytest

from app.models import CertLevel, Role
from app.services.checker import person_problems, problems
from app.services.explain import explain
from app.services.roster import Job, Person, Roster, Window
from app.services.solver import solve

BASIC, ADVANCED = CertLevel.BASIC, CertLevel.ADVANCED
SATURDAY = datetime(2027, 1, 30, 14, tzinfo=UTC)  # 9 in the morning in New York
DAY = timedelta(days=1)


def at(hour, length=4, day=0):
    start = SATURDAY + timedelta(hours=hour - 9) + day * DAY
    return Window(start, start + timedelta(hours=length))


def person(id, cert=BASIC, review=False, hours=40, free=None):
    windows = [at(0, 24, d) for d in range(-7, 7)] if free is None else free
    return Person(
        id, f"Vol {id}", cert, review, hours * 60, ("en",), tuple((w, 1) for w in windows)
    )


def job(id, when, role=Role.PREPARER, cert=BASIC, needed=1):
    return Job(id, when, role, cert, needed)


def random_clinic(seed):
    r = random.Random(seed)
    blocks = [at(r.choice([9, 11, 13]), r.choice([2, 4]), d) for d in range(r.randint(1, 3))]
    if r.random() < 0.3:  # a second block that overlaps the first
        blocks.append(at(10, 4))
    jobs = []
    for when in dict.fromkeys(blocks):
        jobs.append(job(len(jobs), when, needed=r.randint(1, 2)))
        if r.random() < 0.5:
            jobs.append(job(len(jobs), when, cert=ADVANCED))
        if r.random() < 0.6:
            jobs.append(job(len(jobs), when, Role.GREETER))
        if r.random() < 0.95:
            jobs.append(job(len(jobs), when, Role.REVIEWER, ADVANCED))
    people = []
    for i in range(r.randint(4, 9)):
        cert = r.choice([BASIC, ADVANCED])
        free = [
            Window(b.start - timedelta(hours=r.randint(0, 1)), b.end + timedelta(hours=1))
            for b in blocks
            if r.random() < 0.85
        ]
        people.append(
            Person(
                i,
                f"Vol {i}",
                cert,
                cert is ADVANCED and r.random() < 0.7,
                r.choice([4, 6, 8, 12]) * 60,
                tuple(r.sample(["en", "es", "vi"], r.randint(1, 2))),
                tuple((w, r.randint(0, 3)) for w in free),
            )
        )
    return Roster(tuple(people), tuple(jobs))


def some_schedule_exists(roster):
    """Tries every way to fill the seats, using only the checker's rules."""

    @cache
    def fits(person, jobs):
        return not person_problems(roster, {(j, person.id) for j in jobs})

    # Fill the shifts with the fewest candidates first, so dead ends show up early.
    options = {j.id: [p for p in roster.people if fits(p, frozenset({j.id}))] for j in roster.jobs}
    jobs = sorted((j for j in roster.jobs if j.needed), key=lambda j: len(options[j.id]))

    when = {j.id: j.when for j in roster.jobs}
    hours = sum(p.max_minutes for p in roster.people)

    def fill(i, work):
        if i == len(jobs):
            return not problems(roster, {(j, p) for p, theirs in work.items() for j in theirs})
        # Stop as soon as any shift still to fill has too few people who could take it.
        open_to = [
            [p for p in options[j.id] if fits(p, work.get(p.id, frozenset()) | {j.id})]
            for j in jobs[i:]
        ]
        if any(len(able) < j.needed for able, j in zip(open_to, jobs[i:], strict=True)):
            return False
        # Also stop when the shifts left need more hours than anyone has left.
        used = sum(when[j].minutes for theirs in work.values() for j in theirs)
        if used + sum(j.when.minutes * j.needed for j in jobs[i:]) > hours:
            return False
        job, able = jobs[i], open_to[0]
        return any(
            fill(i + 1, work | {p.id: work.get(p.id, frozenset()) | {job.id} for p in team})
            for team in combinations(able, job.needed)
        )

    # With no reviewer seat, or two, no way of filling seats can help.
    if not _one_reviewer_seat(roster):
        return False
    return fill(0, {})


def _one_reviewer_seat(roster):
    seats = {}
    for j in roster.jobs:
        if j.role is Role.REVIEWER:
            seats[j.when] = seats.get(j.when, 0) + j.needed
    return all(seats.get(j.when) == 1 for j in roster.jobs if j.role is Role.PREPARER)


@pytest.mark.parametrize("batch", range(10))
def test_500_random_clinics_never_break_a_hard_rule(batch):
    solved = 0
    for seed in range(batch * 50, batch * 50 + 50):
        roster = random_clinic(seed)
        found = solve(roster, workers=1)
        if found.pairs:
            solved += 1
            assert found.status == "OPTIMAL"
            assert problems(roster, set(found.pairs)) == [], f"clinic {seed}"
        else:
            assert found.status == "INFEASIBLE"
            assert not some_schedule_exists(roster), f"clinic {seed} has a schedule"
            assert explain(roster, workers=1), f"clinic {seed} got no explanation"
    assert 5 <= solved <= 45, "the random clinics should be a mix of possible and impossible"


def test_hand_placed_people_stay():
    crew = (person(1), person(2), person(3, ADVANCED, review=True))
    jobs = (job(1, at(9)), job(2, at(9), Role.REVIEWER, ADVANCED))
    for chosen in (1, 2):
        roster = Roster(crew, jobs, pinned=frozenset({(1, chosen)}))
        assert (1, chosen) in solve(roster).pairs


REVIEW = job(90, at(9), Role.REVIEWER, ADVANCED)
REVIEWER = person(90, ADVANCED, review=True)

# Each clinic is impossible for a known reason: its name, the roster, the rules that must be
# named, and words the message must contain.
IMPOSSIBLE = [
    (
        "nobody advanced",
        Roster((person(1), REVIEWER), (job(1, at(9), cert=ADVANCED), REVIEW)),
        {"CERTIFICATION"},
        "Saturday 9 to 1 needs one more Advanced preparer",
    ),
    (
        "nobody free",
        Roster((person(1, free=[at(14)]), REVIEWER), (job(1, at(9)), REVIEW)),
        {"AVAILABILITY"},
        "isn't available then",
    ),
    (
        "free for half of it",
        Roster((person(1, free=[at(9, 2)]), REVIEWER), (job(1, at(9)), REVIEW)),
        {"AVAILABILITY"},
        "Saturday 9 to 1",
    ),
    (
        "no trained reviewer",
        Roster((person(1), person(2, ADVANCED)), (job(1, at(9)), REVIEW)),
        {"REVIEWER"},
        "isn't a trained reviewer",
    ),
    (
        "out of hours",
        Roster((person(1, hours=2), REVIEWER), (job(1, at(9)), REVIEW)),
        {"MAX_HOURS"},
        "4 hours, over their limit of 2",
    ),
    (
        "too few people",
        Roster((person(1), REVIEWER), (job(1, at(9), needed=3), REVIEW)),
        {"STAFFING"},
        "Saturday 9 to 1 needs two more Basic preparers",
    ),
    (
        "two places at once",
        Roster(
            (person(1), REVIEWER),
            (job(1, at(9)), REVIEW, job(2, at(11), Role.GREETER)),
        ),
        {"STAFFING", "OVERLAP"},
        "already working then",
    ),
    (
        "no reviewer shift",
        Roster((person(1), REVIEWER), (job(1, at(9)),)),
        {"ONE_REVIEWER"},
        "Saturday 9 to 1 has no reviewer shift",
    ),
    (
        "two reviewers asked for",
        Roster(
            (person(1), REVIEWER, person(91, ADVANCED, review=True)),
            (job(1, at(9)), job(90, at(9), Role.REVIEWER, ADVANCED, needed=2)),
        ),
        {"ONE_REVIEWER"},
        "asks for 2 reviewers",
    ),
    (
        "nobody at all",
        Roster((), (job(1, at(9)), REVIEW)),
        {"STAFFING"},
        "needs one more reviewer",
    ),
]


@pytest.mark.parametrize(
    ("roster", "rules", "words"), [c[1:] for c in IMPOSSIBLE], ids=[c[0] for c in IMPOSSIBLE]
)
def test_impossible_clinics_name_the_rules_in_conflict(roster, rules, words):
    assert solve(roster).status == "INFEASIBLE"
    assert not some_schedule_exists(roster)
    conflicts = explain(roster)
    named = {rule for c in conflicts for rule in c.rules}
    assert rules <= named, conflicts
    assert named <= rules | {"STAFFING", "OVERLAP"}, conflicts
    assert any(words in c.message for c in conflicts), conflicts
