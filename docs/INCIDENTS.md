# Incidents

Real failures found while building, and the test that now catches each one.

## 1. The overlap rule stalled for 46 seconds under a race

**What happened.** With a plain `INSERT`, 100 parallel requests for one slot still made exactly one booking, but the losers sometimes waited on each other. Postgres ended those waits one at a time, a second apart. In 5 trial rounds, 56 of 495 losers failed as deadlocks and one round took 46 seconds.

**Fix.** `INSERT ... ON CONFLICT DO NOTHING`, which Postgres runs without that wait. The same 5 rounds took about 0.1 seconds each, with no deadlocks. The overlap rule still makes the decision.

**Caught by.** `make race-test`, which needs all 99 losers to get a clean 409 in every round.
