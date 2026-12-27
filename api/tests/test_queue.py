import threading
from concurrent.futures import ThreadPoolExecutor

import httpx

from scripts.server import running_api


def volunteers(clinic, *certs):
    for i, cert in enumerate(certs, 1):
        clinic(
            "INSERT INTO volunteer (display_name, cert_level, max_hours) VALUES (:n, :c, 8)",
            n=f"Vol {i}",
            c=cert,
        )


def walk_in(c, complexity):
    r = c.post("/queue/checkin", json={"complexity": complexity})
    assert r.status_code == 201, r.text
    return r.json()["guest_label"]


def test_50_parallel_preparers_never_share_a_guest(clinic, client):
    volunteers(clinic, *["ADVANCED"] * 50)
    desk = client("CHECK_IN")
    guests = {walk_in(desk, "SIMPLE") for _ in range(30)}
    preparers = [client("PREPARER", i) for i in range(1, 51)]
    gate = threading.Barrier(50)

    def pull(c):
        gate.wait()
        return c.post("/queue/next")

    with ThreadPoolExecutor(50) as pool:
        replies = list(pool.map(pull, preparers))
    called = [r.json()["guest_label"] for r in replies if r.status_code == 200]
    assert len(called) == 30 and set(called) == guests
    assert sum(r.status_code == 204 for r in replies) == 20


def test_one_preparer_pressing_next_many_times_holds_one_guest(clinic, client):
    volunteers(clinic, "ADVANCED")
    for _ in range(10):
        walk_in(client(), "SIMPLE")
    c = client("PREPARER", 1)
    with ThreadPoolExecutor(10) as pool:
        codes = list(pool.map(lambda _: c.post("/queue/next").status_code, range(10)))
    assert codes.count(200) == 1 and codes.count(409) == 9


def test_basic_preparer_never_gets_a_complex_return(clinic, client):
    volunteers(clinic, "BASIC")
    walk_in(client(), "COMPLEX")
    c = client("PREPARER", 1)
    assert c.post("/queue/next").status_code == 204
    simple = walk_in(client(), "SIMPLE")
    assert c.post("/queue/next").json()["guest_label"] == simple


def test_policy_decides_who_an_advanced_preparer_sees(clinic, client):
    volunteers(clinic, "ADVANCED", "ADVANCED")
    boss = client()
    simple, hard = walk_in(boss, "SIMPLE"), walk_in(boss, "COMPLEX")
    boss.put("/clinic/policy", json={"policy": "FIRST_COME"})
    assert [e["guest_label"] for e in boss.get("/queue").json()] == [simple, hard]
    boss.put("/clinic/policy", json={"policy": "CERT_AWARE"})
    assert [e["guest_label"] for e in boss.get("/queue").json()] == [hard, simple]
    assert client("PREPARER", 1).post("/queue/next").json()["guest_label"] == hard
    assert client("PREPARER", 2).post("/queue/next").json()["guest_label"] == simple


def test_returned_guest_goes_to_the_front(clinic, client):
    volunteers(clinic, "ADVANCED", "ADVANCED")
    boss = client()
    first = walk_in(boss, "SIMPLE")
    entry = client("PREPARER", 1).post("/queue/next").json()
    walk_in(boss, "COMPLEX")
    assert client("CHECK_IN").post(f"/queue/{entry['id']}/return").status_code == 403
    assert boss.post(f"/queue/{entry['id']}/return").status_code == 204
    assert client("PREPARER", 2).post("/queue/next").json()["guest_label"] == first


def test_only_the_right_preparer_can_finish(clinic, client):
    volunteers(clinic, "BASIC", "BASIC")
    walk_in(client(), "SIMPLE")
    one, two = client("PREPARER", 1), client("PREPARER", 2)
    id = one.post("/queue/next").json()["id"]
    assert two.post(f"/queue/{id}/finish").status_code == 409
    assert one.post(f"/queue/{id}/finish").status_code == 204
    assert client().get("/queue").json() == []


def test_a_booking_checks_in_once(clinic, client):
    c = client("CHECK_IN")
    slot = {"station_id": 1, "start": "2027-01-30T09:00:00-05:00", "complexity": "COMPLEX"}
    a = c.post("/appointments", json=slot).json()
    with ThreadPoolExecutor(5) as pool:
        replies = list(
            pool.map(lambda _: c.post("/queue/checkin", json={"appointment_id": a["id"]}), range(5))
        )
    codes = [r.status_code for r in replies]
    assert codes.count(201) == 1 and codes.count(409) == 4
    entry = c.get("/queue").json()[0]
    assert (entry["guest_label"], entry["needed_cert"]) == (a["guest_label"], "ADVANCED")


def test_browsers_hear_about_a_new_guest():
    with (
        running_api("events", 22121) as (base, _),
        httpx.Client(base_url=base, timeout=10) as c,
    ):
        c.post("/session", json={"role": "CHECK_IN"})
        with c.stream("GET", "/events") as stream:
            events = (line for line in stream.iter_lines() if line.startswith("event"))
            assert next(events) == "event: ready"
            walk_in(c, "SIMPLE")
            assert "event: queue" in events
