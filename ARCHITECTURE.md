# Tax Site Scheduler: architecture

> How `SPEC.md` gets built. If the two disagree, `SPEC.md` wins.

Versions were checked on December 27, 2026. Pin exact versions in the lockfile during setup, and use the newest patch release of the version shown.

## 1. System at a glance

```mermaid
flowchart LR
  UI[React app] -->|REST| API[FastAPI] --> PG[(PostgreSQL)]
  PG -->|notify| API -->|server-sent events| UI
  API --> SOL[solver worker: CP-SAT]
  GEN[clinic generator] --> PG & SIM[SimPy simulator] --> REP[policy report]
```

## 2. Tech stack

| Tool | Version | Job, and why this one |
|---|---|---|
| React, TypeScript, Vite | 19.3, 8.4 | App screens |
| TanStack Query | 5 | Server state, retries, cache updates from events |
| FastAPI, Pydantic | 0.169, 2.14 | API with typed schemas |
| SQLAlchemy, Alembic | 2.1, 1.20 | Data access and migrations |
| PostgreSQL | 18 | Data, overlap rule, notifications |
| OR-Tools CP-SAT | 9.15 | Shift assignment |
| SimPy | 4.1 | Clinic simulation |
| Playwright, axe | 1.66, 4.14 | Browser and accessibility tests |

## 3. Folder tree

```text
tax-scheduler/
  api/
    app/{main,db,models,schemas,auth,events}.py
    app/routers/{session,clinic,shifts,appointments,checkin,assignments,live,demo}.py
    app/services/{booking,queue,ordering,roster,schedule,solver,checker,explain,demo}.py
    migrations/  tests/
  web/
    src/pages/{Week,CheckIn,Preparer,Home}.tsx
    src/{components,api,hooks}/
    e2e/
  sim/{generate,clinic,policies,report}.py  params.yaml  tests/
  scripts/                     # race and load tests, README numbers, release check
  openapi.json                 # generated, used to create the typed client
  compose.yaml
```

Every repo also has `README.md`, `SPEC.md`, `ARCHITECTURE.md`, `Makefile`, `.env.example`, `.github/workflows/ci.yml`, and `docs/` with `PLAN.md`, `DECISIONS.md`, `INCIDENTS.md` and `RESULTS.md`.

## 4. Data and external services

| Source or service | Access | Limits and traps |
|---|---|---|
| Synthetic clinic generator | In the repo, seeded | Arrivals, no-shows, complexity and service times from `params.yaml` |
| Certification levels | IRS volunteer program names: Basic and Advanced | Used as labels only |

## 5. Schemas and interfaces

```sql
CREATE EXTENSION btree_gist;
clinic(id = 1, timezone, policy)                          -- policy: FIRST_COME, CERT_AWARE
station(id, name)
schedule_job(id, status, created_at, result jsonb)
volunteer(id, display_name, cert_level, can_review bool, max_hours, languages text[])
availability(volunteer_id, during tstzrange, preference int)
shift(id, during tstzrange, role, min_cert, needed)      -- role: GREETER, PREPARER, REVIEWER
assignment(shift_id, volunteer_id, source, PRIMARY KEY (shift_id, volunteer_id))
appointment(id, station_id, guest_label, during tstzrange, complexity, language,
            status, version int,
            EXCLUDE USING gist (station_id WITH =, during WITH &&)
            WHERE (status <> 'CANCELLED'))
queue_entry(id, appointment_id, guest_label, kind, needed_cert, language, arrived_at,
            returned_at, called_at, called_by, finished_at)   -- one open guest per called_by
```
```text
POST /appointments            201 | 409 {next_slots: [3]}
PATCH /appointments/{id}      If-Match: version  | 412 when stale
POST /queue/checkin           POST /queue/next   200 | 204 when nobody fits | 409 when busy
POST /queue/{id}/finish       POST /queue/{id}/return   back to the front
POST /assignments             204 | 409 with the rules it would break
PATCH /shifts/{id}            change how many people a shift needs
POST /schedule/solve          202 {job_id}       GET /schedule/jobs/{id}
GET  /events                  server-sent events: queue, booking, schedule
POST /demo/reset              loads the sample clinic
```

## 6. Core logic

**Booking.** Insert and let the constraint decide. On violation, find the next three open slots and return 409. No check-then-insert.

**Next person.** `SELECT ... WHERE needed_cert <= :cert ORDER BY <policy> FOR UPDATE SKIP LOCKED LIMIT 1`, then update in the same transaction.

**Solver.** One yes/no variable per volunteer and shift.
- Hard: certification, availability, no overlaps, maximum hours, one reviewer per shift, `needed` filled.
- Soft: preferences, even hours, languages covered.

**Explaining failure.** If there's no solution, solve again with each hard rule softened by a large penalty. The rules that had to bend become the message: "Saturday 9 to 1 needs one more Advanced preparer."

**Simulation.** 200 days with saved seeds. Every policy sees the same arrivals, no-shows and service times.
1. First come, first served.
2. Certification-aware: Advanced preparers take simple returns only when no complex one is waiting.
3. The second, plus overbooking based on the no-show rate.

Report the paired difference in waits, with bootstrap intervals over days, plus preparer idle time and closing overrun.

## 7. Environment variables

"Human" means a person must create the value. Everything else has a working default in `.env.example`.

| Variable | Purpose | Who | Where it goes |
|---|---|---|---|
| `DATABASE_URL` | Postgres | Default from Compose, port 22132 | `.env` |
| `SESSION_SECRET` | Signs demo sessions | Generated | `.env` |
| `DEMO_MODE` | Turns on sample data and nightly reset | Default `true` | `.env` |
| `VITE_API_URL` | API address for the app | Default `http://localhost:22100`. `make demo` leaves it empty, since the API serves the app | `.env` |

## 8. Commands

| Command | What it does |
|---|---|
| `make setup` | Packages, browsers, database, hooks |
| `make verify` | Lint, types, API tests on real Postgres, property tests, browser tests, axe |
| `make demo` | Start everything with the sample clinic loaded |
| `make race-test` | 100 parallel bookings, 20 rounds |
| `make load-test` | 20 seconds of mixed traffic, then checks the database |
| `make simulate` | Policy study and report |
| `make dev` | API and web app on their own ports, reloading as you edit |
| `make api` | Regenerate `openapi.json` and the typed client |
| `make recording` | Remake the recording in the README |
| `make release-check` | Fresh clone, full verify, README numbers against result files, AI assistance note, secrets scan |
| `make clean-data` | List downloaded and rebuilt data with sizes, then delete it. Results and fixtures stay |

## 9. Testing

- **API tests use real Postgres,** since the key rule lives there.
- **Solver property tests** check each hard rule with separate code, not the solver's own.
- **Simulator:** with one station and simple arrivals, waits match the textbook queue formula within 3%.
- **Browser:** each main task by mouse and by keyboard.

## 10. Failure handling

| What goes wrong | What the system does |
|---|---|
| Two coordinators edit one appointment | The second gets 412 and sees the new version |
| Event stream drops | Browser reconnects and refetches |
| Solver takes over 20 seconds | Returns the best schedule so far, marked as not optimal |
| Preparer closes the tab mid-client | Coordinator can return the person to the front of the queue |

## 11. Decisions already made

| Decision | Why | Reconsider when |
|---|---|---|
| Rules in the database | No race in app code can break them |  |
| Server-sent events | Updates go one way, and they reconnect alone | Two-way updates are needed |
| Simple role sign-in for the demo | No personal accounts to protect | A real site wants to use it |

## 12. Cost and limits

$0 locally. A hosted demo needs an app host and a small Postgres. Check free tiers at M5, and don't add a card without asking.

Downloaded and rebuilt data stays in `data/`, out of git. `make clean-data` frees that space once the results are saved.

## 13. Extension points

New work goes through these, so what already works keeps working.

| To add | Do this | Keep stable |
|---|---|---|
| Queue policy | Add a line to `POLICIES` in `services/ordering.py`, then one in `sim/policies.py` | Both use the same ordering code |
| Scheduling rule | Add to the solver and to the separate checker | Hard rules are never broken |
| Screen | New page on the typed client | Keyboard and axe tests |
