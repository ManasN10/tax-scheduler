from concurrent.futures import ThreadPoolExecutor

NINE = "2027-01-30T09:00:00-05:00"


def slot(start=NINE, station=1, complexity="SIMPLE"):
    return {"station_id": station, "start": start, "complexity": complexity}


def test_one_of_100_parallel_bookings_wins(clinic, client):
    c = client("CHECK_IN")
    with ThreadPoolExecutor(100) as pool:
        replies = list(pool.map(lambda _: c.post("/appointments", json=slot()), range(100)))
    codes = [r.status_code for r in replies]
    assert codes.count(201) == 1 and codes.count(409) == 99
    assert all(len(r.json()["next_slots"]) == 3 for r in replies if r.status_code == 409)
    assert clinic("SELECT count(*) FROM appointment")[0][0] == 1


def test_suggested_slots_are_really_open(clinic, client):
    c = client("CHECK_IN")
    for station in (1, 2):
        assert c.post("/appointments", json=slot(station=station)).status_code == 201
    refused = c.post("/appointments", json=slot(complexity="COMPLEX"))
    offers = refused.json()["next_slots"]
    assert offers[0]["station_id"] == 3
    assert offers[0]["start"] == "2027-01-30T14:00:00Z"
    for offer in offers[:1]:
        again = slot(offer["start"], offer["station_id"], "COMPLEX")
        assert c.post("/appointments", json=again).status_code == 201


def test_partial_overlap_is_refused_and_touching_is_fine(clinic, client):
    c = client("CHECK_IN")
    assert c.post("/appointments", json=slot(complexity="COMPLEX")).status_code == 201
    assert c.post("/appointments", json=slot("2027-01-30T09:30:00-05:00")).status_code == 409
    assert c.post("/appointments", json=slot("2027-01-30T10:00:00-05:00")).status_code == 201


def test_outside_hours_is_refused(clinic, client):
    c = client("CHECK_IN")
    assert c.post("/appointments", json=slot("2027-01-30T12:45:00-05:00")).status_code == 422
    assert c.post("/appointments", json=slot("2027-01-31T09:00:00-05:00")).status_code == 422


def test_second_editor_gets_412_with_the_new_version(clinic, client):
    c = client()
    a = c.post("/appointments", json=slot()).json()
    url, first = f"/appointments/{a['id']}", {"If-Match": str(a["version"])}
    moved = c.patch(url, json={"station_id": 2}, headers=first)
    assert moved.status_code == 200 and moved.json()["version"] == 2
    stale = c.patch(url, json={"station_id": 3}, headers=first)
    assert stale.status_code == 412
    assert stale.json()["current"]["station_id"] == 2


def test_moving_onto_a_taken_slot_is_refused(clinic, client):
    c = client()
    c.post("/appointments", json=slot())
    b = c.post("/appointments", json=slot(station=2)).json()
    r = c.patch(f"/appointments/{b['id']}", json={"station_id": 1}, headers={"If-Match": "1"})
    assert r.status_code == 409 and len(r.json()["next_slots"]) == 3


def test_swapping_in_parallel_never_doubles_up(clinic, client):
    """Many moves into one slot at once: at most one lands."""
    c = client()
    starts = [f"2027-01-30T{h:02}:{m}:00-05:00" for h in (10, 11, 12) for m in ("00", "30")]
    ids = [
        c.post("/appointments", json=slot(s, station)).json()["id"]
        for s in starts
        for station in (1, 2, 3)
    ]
    with ThreadPoolExecutor(18) as pool:
        codes = list(
            pool.map(
                lambda id: (
                    c.patch(
                        f"/appointments/{id}",
                        json={"start": NINE, "station_id": 1},
                        headers={"If-Match": "1"},
                    ).status_code
                ),
                ids,
            )
        )
    assert codes.count(200) == 1 and codes.count(409) == 17


def test_cancelling_frees_the_slot(clinic, client):
    c = client()
    a = c.post("/appointments", json=slot()).json()
    c.patch(f"/appointments/{a['id']}", json={"cancel": True}, headers={"If-Match": "1"})
    assert c.post("/appointments", json=slot()).status_code == 201


def test_guests_only_get_a_number(clinic, client):
    c = client("CHECK_IN")
    assert c.post("/appointments", json=slot()).json()["guest_label"].startswith("Guest ")
    named = {**slot(station=2), "guest_label": "A real name"}
    assert c.post("/appointments", json=named).status_code == 422


def test_booking_needs_the_right_role(clinic, client):
    clinic("INSERT INTO volunteer (display_name, cert_level, max_hours) VALUES ('Vol', 'BASIC', 8)")
    assert client(None).post("/appointments", json=slot()).status_code == 401
    assert client("PREPARER", 1).post("/appointments", json=slot()).status_code == 403
