"""Saves measured numbers with the command, commit and date that produced them."""

import json
import subprocess
from datetime import UTC, datetime
from typing import Any

from app.config import ROOT

FOLDER = ROOT / "docs" / "results"


def save(name: str, command: str, numbers: dict[str, Any]) -> None:
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    FOLDER.mkdir(parents=True, exist_ok=True)
    made = {"command": command, "commit": commit, "date": datetime.now(UTC).date().isoformat()}
    path = FOLDER / f"{name}.json"
    path.write_text(json.dumps({"made_by": made, **numbers}, indent=2) + "\n")
    print(f"Saved {path.relative_to(ROOT)}")
