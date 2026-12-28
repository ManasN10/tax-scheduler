# Tax Site Scheduler: spec

> Schedules volunteers and clients at a free tax clinic, and uses simulation to show how much waiting a better policy saves.

**Project 21 of 30** · Web apps · Repo: `tax-scheduler` · Spec version 3, December 27, 2026

This file is the single source of truth for what to build and what "done" means. How it's built is in `ARCHITECTURE.md`.

## 1. Overview

Free tax clinics run on volunteers with different certifications. Walk-ins arrive in waves, appointments run long, and a simple return can be stuck behind a complex one. This app schedules volunteers, runs the check-in queue, and then simulates hundreds of clinic days to compare policies.

**The question:** how much waiting time does a certification-aware queue save, compared with first come, first served?

**Output:** a working scheduler with a one-click sample clinic, plus a policy study with intervals.

**Audience:** full-stack and operations analytics recruiters, and site coordinators as realistic users.

The problem comes from running a real site. Every record in the app is made up.

## 2. Goals

- **G1.** Make double booking impossible, even under heavy load.
- **G2.** Build a volunteer schedule that respects every hard rule, and explain it when none exists.
- **G3.** Give coordinators, check-in staff and preparers a screen each.
- **G4.** Measure three queue policies on the same simulated days.
- **G5.** Be fully usable by keyboard.

## 3. Non-goals

- Preparing tax returns or storing any tax information.
- Real client records, reminders or text messages.
- Multiple organizations.
- Predicting demand from real site data.

## 4. Deliverables

1. React app with three screens and a sample-clinic loader.
2. FastAPI service with a documented API.
3. Schedule solver with plain-language explanations.
4. Clinic simulator and policy report.
5. Accessibility and load test results.

## 5. Acceptance criteria

The project is done when every row is true, with evidence in `docs/RESULTS.md`. Thresholds are targets to test against, not results. If one is missed, publish the measured value and the reason.

| ID | Must be true | How it is checked | Type |
|---|---|---|---|
| AC1 | 100 parallel requests for one slot create exactly one booking, and the rest get HTTP 409 with three open slots | `make race-test`, 20 runs | Build |
| AC2 | No generated schedule breaks a hard rule | Property tests, 500 random clinics | Build |
| AC3 | When no schedule exists, the app names the rules in conflict | Tests on 10 impossible clinics | Build |
| AC4 | Median and 90th percentile waits are reported per policy, with intervals | 200 simulated days, same days for each policy | Build |
| AC5 | Two preparers never pull the same person | 50 parallel "next" requests | Build |
| AC6 | All tasks can be done by keyboard, with no serious accessibility issue | Playwright keyboard run and axe scan | Build |
| AC7 | A visitor loads the sample clinic in one click | Browser test from an empty database | Build |

## 6. Build plan

**Build this as fast as quality allows.** There's no deadline and no padding. It's ready when the rows in section 5 are met, whether that takes 30 minutes or two days, and nothing in section 5 gets cut to save time.

| Part | Estimate |
|---|---|
| Building, including tests and fixes | 1.25 to 1.5 hours |
| Runs unattended | 15 minutes: load tests and simulations |
| Owner's time | 45 minutes: rough service times, trying the screens |
| Ready to publish | About 2 hours |

These are estimates made before building. They leave out pauses for usage limits. Building and unattended runs overlap. Actual times go in `docs/PLAN.md`.

**Fastest order:** write the database rules and the API description first. The solver, the simulator and the three screens can then be built side by side.

| ID | Milestone | Work | Done when |
|---|---|---|---|
| M0 | Booking core | Schema with the overlap rule, booking endpoint, race test | AC1 passes |
| M1 | Queue | Check-in, next-person endpoint, live updates | AC5 passes |
| M2 | Solver | Model, hard rules, conflict explanations | AC2 and AC3 pass |
| M3 | Screens | Week grid, check-in, preparer queue, sample clinic | AC6 and AC7 pass |
| M4 | Simulation | Arrivals, service times, three policies, report | AC4 passes |
| M5 | Hosted demo | Public copy that resets itself | Link works, or the README shows a recording |
| M6 | **Publish** | README, final check from a fresh clone, tag `v1.0.0` | Every Build row has evidence, `make release-check` passes, and the owner makes the repo public |

**M0 is a gate.** Go if the database itself rejects overlapping bookings under the race test, with no locking in app code. Everything else builds on that.

## 7. Rules for data and claims

- Never collect or invent anything that looks like a real client: no Social Security numbers, no income, no addresses. Clients appear as "Guest 14".
- The home page says all data is made up.
- Don't name the real organization or use its logo.
- Present simulation results as "in this model", with the assumptions one click away.

## 8. Changes from the original plan

| Plan said | Now | Why |
|---|---|---|
| Compare three policies | On the same random arrivals for each | Otherwise luck between days hides the difference |
| Overlap rule in Postgres | Added the `btree_gist` extension | The rule mixes an equality and a range, and needs it |
| Drag and drop week grid | Every drag also has a menu action | Drag alone can't be done by keyboard |

## 9. Decisions settled

- **Service times.** Version 1.0.0 uses assumptions based on return complexity: 40 minutes on average for a simple return and 70 for a complex one. They aren't measurements. Anyone can change them in `sim/params.yaml`.

## 10. Later versions

The project is complete without these. Each can be added at any time, in any order. `ARCHITECTURE.md` section 13 shows where each kind of change goes.

| Feature | What it adds | Where it plugs in |
|---|---|---|
| Hosted demo | A public copy that resets itself | `DEMO_MODE` already exists; needs a host |
| Volunteer view | Pick shifts and set availability on a phone | New page on existing endpoints |
| Demand planning | How many volunteers next Saturday needs | Uses the simulator with other inputs |
| Several sites | One coordinator, many clinics | Adds `site_id`; plan a migration |
