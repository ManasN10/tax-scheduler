# Policy report

How long do guests wait under each queue policy? These are results in this model, from 200 simulated days. They aren't measurements of a real clinic.

![Waits by policy](results/policy.png)

## Waits in minutes, with 95% intervals

| Policy | Guests | Median | 90th percentile |
|---|---|---|---|
| First come, first served | Everyone | 6.0 (2.4 to 8.9) | 73.1 (65.7 to 80.6) |
| First come, first served | Simple | 0.0 (0.0 to 0.0) | 36.5 (33.2 to 40.8) |
| First come, first served | Complex | 43.2 (37.9 to 48.2) | 131.1 (117.8 to 146.2) |
| Certification-aware | Everyone | 6.3 (3.0 to 9.2) | 72.2 (64.0 to 78.7) |
| Certification-aware | Simple | 0.0 (0.0 to 0.0) | 41.3 (35.8 to 47.1) |
| Certification-aware | Complex | 37.4 (32.8 to 42.3) | 124.4 (110.9 to 139.7) |
| Certification-aware, plus overbooking | Everyone | 14.9 (11.9 to 17.7) | 85.8 (78.2 to 93.8) |
| Certification-aware, plus overbooking | Simple | 6.2 (2.9 to 9.7) | 54.0 (47.1 to 60.1) |
| Certification-aware, plus overbooking | Complex | 45.8 (41.4 to 52.1) | 145.4 (133.4 to 158.4) |

## Minutes saved compared with first come, first served

Every policy saw the same days, so luck between days cancels out. A negative number means a longer wait.

| Policy | Guests | Median | 90th percentile |
|---|---|---|---|
| Certification-aware | Everyone | -0.3 (-0.8 to 0.1) | 0.9 (-0.4 to 3.7) |
| Certification-aware | Simple | 0.0 (0.0 to 0.0) | -4.8 (-7.4 to -2.4) |
| Certification-aware | Complex | 5.8 (3.4 to 8.0) | 6.7 (2.2 to 12.4) |
| Certification-aware, plus overbooking | Everyone | -8.8 (-10.3 to -7.9) | -12.7 (-16.7 to -9.1) |
| Certification-aware, plus overbooking | Simple | -6.2 (-9.7 to -2.9) | -17.5 (-20.7 to -13.6) |
| Certification-aware, plus overbooking | Complex | -2.6 (-6.4 to -0.1) | -14.3 (-22.0 to -6.8) |

## The day as a whole

| Policy | Guests seen | Preparer idle minutes, all together | Minutes past closing |
|---|---|---|---|
| First come, first served | 30.9 (30.3 to 31.5) | 624.5 (593.2 to 655.9) | 68.1 (58.8 to 77.4) |
| Certification-aware | 30.9 (30.3 to 31.5) | 604.2 (571.5 to 636.9) | 64.1 (55.0 to 73.2) |
| Certification-aware, plus overbooking | 34.3 (33.6 to 34.9) | 546.6 (513.3 to 579.8) | 85.1 (74.5 to 95.2) |

## Assumptions

- The clinic is open 6 hours, with 3 Basic and 2 Advanced preparers. Everyone who gets in is seen, even after closing.
- 18 appointments a day, 3 at a time every 60 minutes. 18% don't show up.
- About 16 walk-ins a day: 40% soon after the doors open, 30% around midday, and the rest at any time.
- 30% of returns are complex and need an Advanced preparer.
- A simple return takes 40 minutes on average and a complex one 70, with a wide spread.
- Overbooking adds 4 appointments a day, enough to replace the expected no-shows.
- Appointments and walk-ins share one queue, and a wait starts at check-in.
- The quality review after preparation isn't modeled.

All of them can be changed in `sim/params.yaml`. Then run `make simulate`.

## How the intervals work

Whole days are redrawn 2,000 times, the same days for every policy. The interval covers the middle 95% of the results. It shows luck between simulated days. It doesn't cover whether the assumptions are right.
