"""Settings, read from the environment or from .env at the repo root."""

import os
import secrets
from dataclasses import dataclass
from functools import cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class Settings:
    database_url: str
    session_secret: str
    demo_mode: bool
    web_origin: str


def _env_file() -> dict[str, str]:
    path = ROOT / ".env"
    if not path.exists():
        return {}
    pairs = (line.split("=", 1) for line in path.read_text().splitlines() if "=" in line)
    return {k.strip(): v.strip() for k, v in pairs if not k.lstrip().startswith("#")}


@cache
def settings() -> Settings:
    values = {**_env_file(), **os.environ}
    return Settings(
        database_url=values.get("DATABASE_URL")
        or "postgresql+psycopg://clinic:clinic@localhost:22132/clinic",
        # Without a saved secret, sessions simply end when the server restarts.
        session_secret=values.get("SESSION_SECRET") or secrets.token_hex(32),
        demo_mode=values.get("DEMO_MODE", "true").lower() == "true",
        web_origin=f"http://localhost:{values.get('WEB_PORT', '22173')}",
    )
