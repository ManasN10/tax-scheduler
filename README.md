# Tax Site Scheduler

**How much waiting does a certification-aware queue save at a free tax clinic, compared with first come, first served?**

<!-- numbers -->
**Answer, in this model:** complex returns wait less, but some simple ones wait longer. Over 200 simulated days, sending complex returns to Advanced preparers first made these differences to waits, with 95% intervals:

| Guests | Median wait | 90th percentile wait |
|---|---|---|
| Complex returns | 5.8 minutes shorter (3.4 to 8.0) | 6.7 minutes shorter (2.2 to 12.4) |
| Simple returns | no clear change (0.0 to 0.0 minutes saved) | 4.8 minutes longer (2.4 to 7.4) |
| Everyone | no clear change (-0.8 to 0.1 minutes saved) | no clear change (-0.4 to 3.7 minutes saved) |

Three numbers:

- **5.8 minutes** off the median wait for complex returns, which was 43.2 minutes under first come, first served.
- **3.4 more guests a day** with overbooking, which made the median wait 8.8 minutes longer (7.9 to 10.3) for everyone.
- **20 of 20 races** between 100 parallel requests for one slot ended with exactly one booking.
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
