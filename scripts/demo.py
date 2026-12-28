"""Prepares the database, loads the sample clinic if it's empty, and serves the app."""

import os

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy.orm import Session

from app.config import ROOT
from app.db import engine
from app.models import Clinic
from app.services.demo import load_sample

command.upgrade(Config(ROOT / "alembic.ini"), "head")
with Session(engine()) as db:
    if db.get(Clinic, 1) is None:
        load_sample(db)
port = int(os.environ.get("API_PORT", "22100"))
print(f"\n  Tax Site Scheduler is at http://localhost:{port}  (Ctrl+C stops it)\n", flush=True)
uvicorn.run("app.main:app", port=port, log_level="warning", timeout_graceful_shutdown=2)
