"""Tests run on real Postgres, in their own database, because the key rules live there."""

import os
from collections.abc import Callable, Iterator

from scripts.server import new_database

os.environ["DATABASE_URL"] = new_database("test")
os.environ["SESSION_SECRET"] = "test"
os.environ["DEMO_MODE"] = "true"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.db import engine
from app.main import app

TABLES = (
    "clinic, volunteer, availability, shift, assignment, station, appointment, queue_entry, "
    "schedule_job"
)


@pytest.fixture
def db() -> Iterator[Callable[..., list]]:
    """An empty clinic, and a function that runs SQL."""

    def run(sql: str, **args: object) -> list:
        with engine().begin() as c:
            result = c.execute(text(sql), args)
            return list(result) if result.returns_rows else []

    run(f"TRUNCATE {TABLES} RESTART IDENTITY CASCADE")
    run("ALTER SEQUENCE guest_number RESTART")
    yield run


@pytest.fixture
def clinic(db: Callable[..., list]) -> Callable[..., list]:
    """Three stations, open Saturday January 30, 2027, 9 to 1 in New York."""
    db("INSERT INTO clinic (timezone) VALUES ('America/New_York')")
    db("INSERT INTO station (name) VALUES ('Table 1'), ('Table 2'), ('Table 3')")
    db("""INSERT INTO shift (during, role, min_cert, needed) VALUES
          ('[2027-01-30 09:00-05,2027-01-30 13:00-05)', 'PREPARER', 'BASIC', 2)""")
    return db


@pytest.fixture
def client() -> Iterator[Callable[..., TestClient]]:
    """Makes a signed-in browser. Each one has its own cookies."""

    def make(role: str | None = "COORDINATOR", volunteer_id: int | None = None) -> TestClient:
        c = TestClient(app)
        if role:
            r = c.post("/session", json={"role": role, "volunteer_id": volunteer_id})
            assert r.status_code == 200, r.text
        return c

    yield make
