import time

import pytest

WEEK = "2027-01-28T12:00:00-05:00"
FREE = "[2027-01-30 08:00-05,2027-01-30 18:00-05)"


@pytest.fixture
def staffed(clinic):
    """Two Basic volunteers, one Advanced reviewer, and a Saturday shift that needs all three."""
    clinic("""INSERT INTO shift (during, role, min_cert, needed) VALUES
        ('[2027-01-30 09:00-05,2027-01-30 13:00-05)', 'REVIEWER', 'ADVANCED', 1),
        ('[2027-01-30 13:00-05,2027-01-30 17:00-05)', 'GREETER', 'BASIC', 1)""")
    clinic("""INSERT INTO volunteer (display_name, cert_level, can_review, max_hours) VALUES
        ('Maple', 'BASIC', false, 8), ('Cedar', 'BASIC', false, 8),
        ('Aspen', 'ADVANCED', true, 4)""")
    clinic(
        "INSERT INTO availability (volunteer_id, during, preference) "
        "SELECT id, CAST(:free AS tstzrange), 2 FROM volunteer",
        free=FREE,
    )
    return clinic


def solve(c):
    started = c.post("/schedule/solve", params={"week": WEEK})
    assert started.status_code == 202
    for _ in range(100):
        job = c.get(f"/schedule/jobs/{started.json()['job_id']}").json()
        if job["status"] != "RUNNING":
            return job
        time.sleep(0.05)
    raise AssertionError("the job never finished")


def test_solving_fills_the_week(staffed, client):
    c = client()
    job = solve(c)
    assert job["status"] == "DONE" and job["result"]["solved"] and job["result"]["optimal"]
    shifts = c.get("/shifts").json()
    assert all(len(s["assigned"]) == s["needed"] for s in shifts)


def test_an_impossible_week_says_why_and_changes_nothing(staffed, client):
    c = client()
    solve(c)
    before = c.get("/shifts").json()
    staffed("UPDATE volunteer SET can_review = false")
    result = solve(c)["result"]
    assert not result["solved"]
    assert "REVIEWER" in result["conflicts"][0]["rules"]
    assert c.get("/shifts").json() == before


def test_hand_placing_follows_the_same_rules(staffed, client):
    c = client()
    ok = c.post("/assignments", json={"shift_id": 1, "volunteer_id": 1})
    assert ok.status_code == 204
    review = c.post("/assignments", json={"shift_id": 2, "volunteer_id": 1})
    assert review.status_code == 409
    rules = {b["rule"] for b in review.json()["broken"]}
    assert rules == {"CERTIFICATION", "REVIEWER", "OVERLAP"}
    tired = c.post("/assignments", json={"shift_id": 1, "volunteer_id": 3})
    assert tired.status_code == 204
    over = c.post("/assignments", json={"shift_id": 3, "volunteer_id": 3})
    assert [b["rule"] for b in over.json()["broken"]] == ["MAX_HOURS"]
    full = c.post("/assignments", json={"shift_id": 1, "volunteer_id": 2})
    assert [b["rule"] for b in full.json()["broken"]] == ["STAFFING"]


def test_moving_someone_is_one_step(staffed, client):
    c = client()
    c.post("/assignments", json={"shift_id": 1, "volunteer_id": 3})
    move = {"shift_id": 3, "volunteer_id": 3, "from_shift_id": 1}
    assert c.post("/assignments", json=move).status_code == 204
    assert [len(s["assigned"]) for s in c.get("/shifts").json()] == [0, 0, 1]


def test_solver_keeps_hand_placed_people(staffed, client):
    c = client()
    c.post("/assignments", json={"shift_id": 3, "volunteer_id": 2})
    solve(c)
    afternoon = c.get("/shifts").json()[-1]
    assert afternoon["assigned"] == [{"volunteer_id": 2, "source": "MANUAL"}]


def test_only_a_coordinator_changes_the_schedule(staffed, client):
    desk = client("CHECK_IN")
    assert desk.post("/schedule/solve", params={"week": WEEK}).status_code == 403
    assert desk.post("/assignments", json={"shift_id": 1, "volunteer_id": 1}).status_code == 403
