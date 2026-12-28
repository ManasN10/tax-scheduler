# Incidents

Real failures found while building, and the test that now catches each one.

## 1. The overlap rule stalled for 46 seconds under a race

**What happened.** With a plain `INSERT`, 100 parallel requests for one slot still made exactly one booking, but the losers sometimes waited on each other. Postgres ended those waits one at a time, a second apart. In 5 trial rounds, 56 of 495 losers failed as deadlocks and one round took 46 seconds.

**Fix.** `INSERT ... ON CONFLICT DO NOTHING`, which Postgres runs without that wait. The same 5 rounds took about 0.1 seconds each, with no deadlocks. The overlap rule still makes the decision.

**Caught by.** `make race-test`, which needs all 99 losers to get a clean 409 in every round.

## 2. The test that judges the solver ran for minutes

**What happened.** When the solver says no schedule exists, a test tries every possible schedule to confirm it. On a few of the 500 random clinics that search exploded, and the run was stopped after 100 seconds with no answer.

**Fix.** The search now stops early when a shift has too few people left who could take it, or when the remaining shifts need more hours than anyone has. It still covers every possibility. All 500 clinics take about 20 seconds.

**Caught by.** `api/tests/test_solver.py`, which runs in every `make verify`.

## 3. Buttons said one thing to the eye and another to a screen reader

**What happened.** Free slots on the appointment board showed "Open" but were announced as "Book Table 1 at 5:00 PM". Someone using voice control would say "click Open", and nothing would happen. The accessibility scan rated it serious.

**Fix.** The visible word is now part of the announced name on that button and on two others with the same problem.

**Caught by.** `web/e2e/3-accessibility.spec.ts`, which scans every screen and dialog.

## 4. The solver crashed while reading its own result

**What happened.** In OR-Tools 9.15, `CpSolver.status_name()` with no argument raises a `TypeError`, although its documentation allows that call.

**Fix.** The status returned by `solve()` is passed in.

**Caught by.** Every test in `api/tests/test_solver.py`.

## 5. The accessibility scan sometimes ran too early

**What happened.** One release check failed because the scan started before the week screen had appeared. The same scan had passed several times before.

**Fix.** Each scan first waits for that screen's own heading.

**Caught by.** `make release-check`. The scan then passed 8 times in a row.

## 6. A click could vanish right after a change

**What happened.** The check-in screen announced "Guest 23 moved" before it had redrawn the board. A click in that gap could land on a button that was about to disappear, so nothing happened. One browser test failed this way on GitHub's slower machine after passing everywhere else.

**Fix.** All three screens now redraw first and announce second.

**Caught by.** "the board is up to date by the time a move is announced" in `web/e2e/2-tasks.spec.ts`, which slows the connection down. It fails on the old code.
