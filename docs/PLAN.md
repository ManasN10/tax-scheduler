# Plan and progress

Started December 27, 2026, 23:38 UTC. Estimates are from `SPEC.md` section 6.

To resume: run `make setup`, then continue at the first unchecked box.

- [x] **M0 Booking core** (AC1). Started 23:38, gate passed
  - [x] Schema with the overlap rule
  - [x] Booking, moving and cancelling, with 409 and 412 replies
  - [x] Race test, 20 rounds of 100
- [x] **M1 Queue** (AC5): check-in, next person, live updates
- [x] **M2 Solver** (AC2, AC3): model, separate checker, explanations
- [x] **M3 Screens** (AC6, AC7): week grid, check-in, preparer, sample clinic
- [x] **M4 Simulation** (AC4): 200 days, three policies, report
- [x] **M5 Demo**: recording in the README (hosting is optional and the owner's choice)
- [ ] **M6 Publish**
  - [x] README with numbers from the result files
  - [x] `make release-check` passes from a fresh clone
  - [ ] Owner tries the screens and reviews the code
  - [ ] Tag `v1.0.0` and make the repo public

All building finished in about 35 minutes, against an estimate of 1.25 to 1.5 hours.
