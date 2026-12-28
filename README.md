# Tax Site Scheduler

**How much waiting does a certification-aware queue save at a free tax clinic, compared with first come, first served?**

<!-- numbers -->
<!-- /numbers -->

The app behind it schedules volunteers, books appointments and runs the check-in queue. Every record in it is made up, and guests are only ever a number.

![A walk through the app: load the sample clinic, fill the week, see why an impossible week fails, call a guest](docs/demo.gif)

## How it works

```mermaid
flowchart LR
  UI[React app] -->|REST| API[FastAPI] --> PG[(PostgreSQL)]
  PG -->|notify| API -->|server-sent events| UI
  API --> SOL[Schedule solver: CP-SAT]
  GEN[Made-up clinic] --> PG & SIM[SimPy simulator] --> REP[Policy report]
```

- **Double booking is impossible.** Postgres itself rejects overlapping appointments. App code never checks first.
- **Schedules follow every hard rule,** and a separate checker confirms it. When no schedule exists, the app names the rules in conflict.
- **The live queue and the simulator share their ordering code,** so the study tests the policy the app runs.
- **Everything works by keyboard.** The browser tests do each main task twice, once without a mouse.

## Run it

You need Docker, [uv](https://docs.astral.sh/uv/), and Node.js 22 or newer.

```sh
make setup
make demo
```

Then open http://localhost:22100. `make verify` runs every test, and `make simulate` repeats the study.

## How sure is this?

- The intervals cover luck between simulated days. They don't cover whether the assumptions are right.
- Service times, no-shows and arrivals are assumptions, not measurements from a real clinic. They're listed in the [policy report](docs/POLICY_REPORT.md) and can be changed in [`sim/params.yaml`](sim/params.yaml).
- Every policy saw the same people on the same days. With one station and simple arrivals, the simulator matches the textbook waiting time within 3%.
- Evidence for each acceptance check is in [`docs/RESULTS.md`](docs/RESULTS.md).

## What went wrong

- **The overlap rule stalled for 46 seconds.** With a plain insert, parallel requests for one slot waited on each other until Postgres broke the deadlocks. Changing how the insert handles conflicts fixed it.
- **The test that judges the solver ran for minutes.** Its search through every possible schedule exploded on a few clinics, so it now drops hopeless branches early.
- **Buttons told screen readers something other than what they showed.** The accessibility scan caught it.

The details are in [`docs/INCIDENTS.md`](docs/INCIDENTS.md).

## What could come next

- A hosted copy that resets itself every night
- A phone page where volunteers pick shifts and set availability
- Planning how many volunteers next Saturday needs
- Several sites under one coordinator

## Sources

- Certification names come from the IRS volunteer tax programs, [VITA and TCE](https://www.irs.gov/individuals/irs-tax-volunteers). They're used only as labels.
- Postgres [exclusion constraints](https://www.postgresql.org/docs/18/ddl-constraints.html#DDL-CONSTRAINTS-EXCLUSION), Google [OR-Tools](https://developers.google.com/optimization), and [SimPy](https://simpy.readthedocs.io/).

## AI assistance

Built with help from Claude (Anthropic) via Claude Code; I reviewed, tested and verified the code and results.
