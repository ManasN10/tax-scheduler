# Results

Each row names the command that produced it. The files in `docs/results/` also record the commit and date.

| ID | Status | Measured | Evidence |
|---|---|---|---|
| AC1 | Pass | 20 of 20 rounds: one booking, 99 refusals with three open slots each | `make race-test`, `results/race.json` |
| AC5 | Pass | 50 parallel "next" requests for 30 guests: 30 different guests, 20 empty replies | `make test`, `api/tests/test_queue.py` |
| AC2 | Pass | 500 random clinics: no schedule breaks a rule in the separate checker. When the solver says none exists, an exhaustive search agrees | `make test`, `api/tests/test_solver.py` |
| AC3 | Pass | 10 of 10 impossible clinics name the rules in conflict | `make test`, `api/tests/test_solver.py` |
