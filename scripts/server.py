"""Starts the real API on a new scratch database, for tests that need true parallel load."""

import os
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
from sqlalchemy import create_engine, text

from app.config import ROOT


def new_database(label: str) -> str:
    """Creates an empty database on the in-memory test server and returns its address."""
    port = os.environ.get("SCRATCH_PORT", "22133")
    server = f"postgresql+psycopg://clinic:clinic@localhost:{port}"
    name = f"{label}_{time.time_ns()}"
    with create_engine(f"{server}/clinic", isolation_level="AUTOCOMMIT").connect() as c:
        c.execute(text(f'CREATE DATABASE "{name}"'))
    url = f"{server}/{name}"
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=ROOT,
        env={**os.environ, "DATABASE_URL": url},
        check=True,
    )
    return url


@contextmanager
def running_api(label: str, port: int) -> Iterator[tuple[str, str]]:
    """Yields the API address and the database address."""
    url = new_database(label)
    server = subprocess.Popen(
        [
            *(sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)),
            *("--log-level", "warning", "--timeout-graceful-shutdown", "2"),
        ],
        cwd=ROOT,
        env={**os.environ, "DATABASE_URL": url, "PYTHONPATH": f"{ROOT / 'api'}:{ROOT}"},
    )
    base = f"http://127.0.0.1:{port}"
    try:
        for _ in range(100):
            try:
                httpx.get(f"{base}/health").raise_for_status()
                break
            except httpx.HTTPError:
                time.sleep(0.1)
        else:
            raise RuntimeError("the API did not start")
        yield base, url
    finally:
        server.terminate()
        server.wait(10)
