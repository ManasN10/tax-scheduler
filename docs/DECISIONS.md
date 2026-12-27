# Decisions

| What | Why | How to undo |
|---|---|---|
| Bookings use `INSERT ... ON CONFLICT DO NOTHING` | Same database rule, but parallel inserts can't deadlock. See `INCIDENTS.md` | Drop the clause in `booking.py` |
| Tests use a second, in-memory Postgres (`scratch`) | They can't touch demo data, and nothing needs cleaning up | Point `scripts/server.py` at `db` |
| Guests get a number from the database and no name can be sent | Nobody can store a real client by accident | None planned |
| Added a `station` table and a one-row `clinic` table | Appointments need a table to sit at, and times need a time zone | New migration |
| Ports are 22100 to 22133 instead of 8000 and 5432 | Several projects run on one computer | `.env` |
| A simple return is booked for 30 minutes and a complex one for 60 | Whole slots are easy to read; the simulator uses its own service times | `LENGTH` in `booking.py` |
| "One reviewer per shift" means one reviewer for every time returns are being prepared | Greeter-only times have nothing to review | `solver.py`, `checker.py` and `explain.py` |
| Bending one rule for one person costs less than an empty seat when explaining | The message names the rule in the way, not just "one short" | `PENALTY` in `explain.py` |
| Placing a volunteer by hand locks that volunteer and shift row | Two coordinators can't overfill a shift. Client bookings still rely only on the database rule | `schedule.assign` |
| The solver never moves people placed by hand | A coordinator's choice wins | Unpin in `schedule.load` |
