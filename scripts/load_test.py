"""Mixed traffic for 20 seconds: a far busier clinic than any real one.

Ten desks book and check people in while ten preparers call and finish guests. Afterward the
database is checked for the two things that must never happen.
"""

import random
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import httpx
from sqlalchemy import create_engine, text

from scripts.results import save
from scripts.server import running_api

SECONDS, DESKS, PREPARERS = 20, 10, 10

DOUBLE_BOOKED = """
SELECT count(*) FROM appointment a JOIN appointment b
ON a.id < b.id AND a.station_id = b.station_id AND a.during && b.during
AND a.status <> 'CANCELLED' AND b.status <> 'CANCELLED'
"""
TWO_GUESTS_AT_ONCE = """
SELECT count(*) FROM queue_entry a JOIN queue_entry b
ON a.id < b.id AND a.called_by = b.called_by
AND tstzrange(a.called_at, a.finished_at) && tstzrange(b.called_at, b.finished_at)
"""


def main() -> int:
    codes: Counter[int] = Counter()
    times: list[float] = []
    pairs: list[tuple[int, str]] = []

    with running_api("load", 22123) as (base, url):
        httpx.post(f"{base}/demo/reset").raise_for_status()
        stop = time.monotonic() + SECONDS

        def send(c: httpx.Client, method: str, path: str, **body: object) -> httpx.Response:
            began = time.perf_counter()
            r = c.request(method, path, **body)  # type: ignore[arg-type]
            times.append(time.perf_counter() - began)
            codes[r.status_code] += 1
            return r

        def desk(seed: int) -> None:
            pick = random.Random(seed)
            with httpx.Client(base_url=base, timeout=30) as c:
                c.post("/session", json={"role": "CHECK_IN"})
                shifts = [s for s in c.get("/shifts").json() if s["role"] == "PREPARER"]
                while time.monotonic() < stop:
                    slot = {
                        "station_id": pick.randint(1, 3),
                        "start": pick.choice(shifts)["start"],
                        "complexity": pick.choice(["SIMPLE", "COMPLEX"]),
                    }
                    r = send(c, "POST", "/appointments", json=slot)
                    if r.status_code == 201:
                        a = r.json()
                        send(
                            c,
                            "PATCH",
                            f"/appointments/{a['id']}",
                            json={"cancel": True},
                            headers={"If-Match": str(a["version"])},
                        )
                    send(c, "POST", "/queue/checkin", json={"complexity": slot["complexity"]})
                    send(c, "GET", "/queue")

        def preparer(id: int) -> None:
            with httpx.Client(base_url=base, timeout=30) as c:
                c.post("/session", json={"role": "PREPARER", "volunteer_id": id})
                while time.monotonic() < stop:
                    r = send(c, "POST", "/queue/next")
                    if r.status_code == 200:
                        pairs.append((id, r.json()["guest_label"]))
                        send(c, "POST", f"/queue/{r.json()['id']}/finish")

        with ThreadPoolExecutor(DESKS + PREPARERS) as pool:
            work = [pool.submit(desk, n) for n in range(DESKS)]
            work += [pool.submit(preparer, n) for n in range(1, PREPARERS + 1)]
            for w in work:
                w.result()
        with create_engine(url).connect() as db:
            double = db.execute(text(DOUBLE_BOOKED)).scalar_one()
            both = db.execute(text(TWO_GUESTS_AT_ONCE)).scalar_one()
    shared = len(pairs) - len({guest for _, guest in pairs})
    errors = sum(count for code, count in codes.items() if code >= 500)
    numbers = {
        "seconds": SECONDS,
        "people": DESKS + PREPARERS,
        "requests": len(times),
        "requests_per_second": round(len(times) / SECONDS),
        "p50_ms": round(statistics.median(times) * 1000, 1),
        "p95_ms": round(statistics.quantiles(times, n=20)[-1] * 1000, 1),
        "server_errors": errors,
        "double_bookings": double,
        "guests_called_twice": shared,
        "preparers_with_two_guests": both,
    }
    print(numbers)
    save("load", "make load-test", numbers)
    return 1 if errors or double or shared or both else 0


if __name__ == "__main__":
    sys.exit(main())
