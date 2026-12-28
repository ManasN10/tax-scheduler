"""Writes openapi.json, which the web app's typed client is generated from.

With --check it only compares, so a changed API can't ship with an old client.
"""

import json
import sys

from app.config import ROOT
from app.main import app

path = ROOT / "openapi.json"
wanted = json.dumps(app.openapi(), indent=2) + "\n"
if "--check" not in sys.argv:
    path.write_text(wanted)
elif path.read_text() != wanted:
    sys.exit("openapi.json is out of date. Run `make api`.")
