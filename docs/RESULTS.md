# Results

Each row names the command that produced it. The files in `docs/results/` also record the commit and date.

| ID | Status | Measured | Evidence |
|---|---|---|---|
| AC1 | Pass | 20 of 20 rounds: one booking, 99 refusals with three open slots each | `make race-test`, `results/race.json` |
| AC5 | Pass | 50 parallel "next" requests for 30 guests: 30 different guests, 20 empty replies | `make test`, `api/tests/test_queue.py` |
| AC2 | Pass | 500 random clinics: no schedule breaks a rule in the separate checker. When the solver says none exists, an exhaustive search agrees | `make test`, `api/tests/test_solver.py` |
| AC3 | Pass | 10 of 10 impossible clinics name the rules in conflict | `make test`, `api/tests/test_solver.py` |
| AC4 | Pass | Median and 90th percentile waits with 95% intervals for three policies, on the same 200 days | `make simulate`, `POLICY_REPORT.md`, `results/policy.json` |
| AC6 | Pass | Each main task done with the keyboard alone. The axe scan finds nothing on 9 screens and dialogs | `make e2e`, `web/e2e/2-tasks.spec.ts` and `3-accessibility.spec.ts` |
| AC7 | Pass | One click from an empty database to the sample clinic | `make e2e`, `web/e2e/1-first-visit.spec.ts` |

## Load test

`make load-test` runs 20 seconds of mixed traffic from 10 desks and 10 preparers who never pause. Numbers are in `results/load.json`: no server errors, no double bookings, and no guest called twice. It ran on a shared 4-core cloud machine, so response times are rough.

## Release check

`make release-check` passed on December 28, 2026 at commit `6cceeed`: fresh clone, setup, 55 API and simulator tests, 13 browser tests, and the demo. No secrets or personal paths were found in any commit. All rows above were last checked at that commit.
