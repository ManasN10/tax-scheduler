"""Writes openapi.json, which the web app's typed client is generated from."""

import json

from app.config import ROOT
from app.main import app

(ROOT / "openapi.json").write_text(json.dumps(app.openapi(), indent=2) + "\n")
