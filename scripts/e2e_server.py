"""Serves the built app on a new, empty database for the browser tests."""

import os
import sys

from scripts.server import new_database

os.environ["DATABASE_URL"] = new_database("browser")
port = os.environ.get("E2E_PORT", "22110")
os.execv(
    sys.executable,
    [sys.executable, "-m", "uvicorn", "app.main:app", "--port", port, "--log-level", "warning"],
)
