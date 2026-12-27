from datetime import UTC, datetime, timedelta
from itertools import pairwise
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from app.config import settings
from app.db import engine
from app.services import schedule
from app.services.demo import seconds_until_reset
from app.services.solver import solve
from sim.generate import sample_clinic


def test_sample_loads_from_an_empty_database(db, client):
    visitor = client(None)
    assert visitor.get("/clinic").json()["loaded"] is False
    assert visitor.post("/demo/reset").status_code == 204
    clinic = visitor.get("/clinic").json()
    assert clinic["loaded"] and len(clinic["volunteers"]) == 14
    boss = client()
    assert len(boss.get("/queue").json()) == 5
    # Loading it again starts over instead of adding more.
    assert visitor.post("/demo/reset").status_code == 204
    assert len(boss.get("/queue").json()) == 5
    assert db("SELECT min(guest_label) FROM appointment")[0][0] == "Guest 1"


def test_sample_week_can_be_staffed_every_day_of_the_year(db, client):
    client(None).post("/demo/reset")
    shift = client().get("/shifts").json()[0]
    with Session(engine()) as s:
        day = datetime.fromisoformat(shift["start"])
        roster, _ = schedule.load(s, *schedule.week_of(day, "America/New_York"))
    assert len(roster.jobs) == 16
    assert solve(roster).pairs
    for week in range(53):  # appointments must never overlap, or loading would fail
        sample = sample_clinic(datetime(2027, 1, 3, 12, tzinfo=UTC) + timedelta(weeks=week))
        taken = sorted((a["station_id"], a["start"], a["end"]) for a in sample.appointments)
        for a, b in pairwise(taken):
            assert a[0] != b[0] or a[2] <= b[1]


def test_reset_is_off_outside_demo_mode(db, client, monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "false")
    settings.cache_clear()
    assert client(None).post("/demo/reset").status_code == 403
    monkeypatch.undo()
    settings.cache_clear()


def test_nightly_reset_time():
    zone = ZoneInfo("America/New_York")
    assert seconds_until_reset(datetime(2027, 1, 5, 2, tzinfo=zone)) == 3600
    assert seconds_until_reset(datetime(2027, 1, 5, 4, tzinfo=zone)) == 23 * 3600
    # The night the clocks go forward is an hour shorter.
    assert seconds_until_reset(datetime(2027, 3, 13, 4, tzinfo=zone)) == 22 * 3600
