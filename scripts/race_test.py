"""AC1: 100 parallel requests for one slot, 20 rounds, over real HTTP and real Postgres."""

import statistics
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import create_engine, text

from scripts.results import save
from scripts.server import running_api

ROUNDS, PARALLEL = 20, 100

CLINIC = """
INSERT INTO clinic (timezone) VALUES ('America/New_York');
INSERT INTO station (name) VALUES ('Table 1'), ('Table 2');
INSERT INTO shift (during, role, min_cert, needed)
SELECT tstzrange(d, d + interval '4 hours'), 'PREPARER', 'BASIC', 2
FROM generate_series('2027-02-01 14:00Z'::timestamptz, '2027-02-28 14:00Z', '1 day') AS d
"""


def main() -> int:
    good_rounds = 0
    waits: list[float] = []
    with running_api("race", 22120) as (base, url):
        with create_engine(url).begin() as c:
            for statement in CLINIC.split(";"):
                c.execute(text(statement))
        clients = [httpx.Client(base_url=base, timeout=30) for _ in range(PARALLEL)]
        cookies = clients[0].post("/session", json={"role": "CHECK_IN"}).cookies
        for client in clients:
            client.cookies = cookies
            client.get("/health")  # opens the connection before the race starts
        with ThreadPoolExecutor(PARALLEL) as pool:
            for day in range(1, ROUNDS + 1):
                start = f"2027-02-{day:02}T14:00:00Z"
                slot = {"station_id": 1, "start": start, "complexity": "SIMPLE"}
                gate = threading.Barrier(PARALLEL)

                def request(
                    client: httpx.Client,
                    slot: dict[str, object] = slot,
                    gate: threading.Barrier = gate,
                ) -> tuple[int, int, float]:
                    gate.wait()
                    began = time.perf_counter()
                    r = client.post("/appointments", json=slot)
                    took = time.perf_counter() - began
                    return r.status_code, len(r.json().get("next_slots", [])), took

                replies = list(pool.map(request, clients))
                waits += [took for _, _, took in replies]
                won = sum(code == 201 for code, _, _ in replies)
                refused = sum(code == 409 and slots == 3 for code, slots, _ in replies)
                good_rounds += won == 1 and refused == PARALLEL - 1
        with create_engine(url).begin() as c:
            rows = c.execute(text("SELECT count(*) FROM appointment")).scalar_one()
    print(f"{good_rounds} of {ROUNDS} rounds had one booking and {PARALLEL - 1} refusals")
    save(
        "race",
        "make race-test",
        {
            "rounds": ROUNDS,
            "parallel": PARALLEL,
            "good_rounds": good_rounds,
            "bookings_in_database": rows,
            "p95_ms": round(statistics.quantiles(waits, n=20)[-1] * 1000),
        },
    )
    return 0 if good_rounds == ROUNDS and rows == ROUNDS else 1


if __name__ == "__main__":
    sys.exit(main())
