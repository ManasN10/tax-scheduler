"""Fills the numbers in README.md from the result files. With --check it only compares."""

import json
import re
import sys
from typing import Any

from app.config import ROOT


def result(name: str) -> Any:
    return json.loads((ROOT / "docs" / "results" / f"{name}.json").read_text())


def change(e: dict[str, float], better: str, worse: str) -> str:
    if e["low"] <= 0 <= e["high"]:
        return f"no clear change ({e['low']:.1f} to {e['high']:.1f} minutes saved)"
    word = better if e["value"] > 0 else worse
    low, high = sorted((abs(e["low"]), abs(e["high"])))
    return f"{abs(e['value']):.1f} minutes {word} ({low:.1f} to {high:.1f})"


def answer() -> str:
    study, race = result("policy"), result("race")
    saved = study["policies"]["cert_aware"]["saved"]
    over = study["policies"]["cert_aware_overbook"]
    first = study["policies"]["first_come"]
    more = over["day"]["guests_per_day"]["value"] - first["day"]["guests_per_day"]["value"]
    median = first["wait"]["complex"]["median"]["value"]
    helped, hurt = saved["complex"]["median"]["low"] > 0, saved["simple"]["p90"]["high"] < 0
    gist = "complex returns wait less" if helped else "complex returns wait about as long"
    gist += ", but some simple ones wait longer" if hurt else ""
    return "\n".join(
        [
            f"**Answer, in this model:** {gist}. Over "
            f"{study['days']} simulated days, sending complex returns to Advanced preparers first "
            f"made these differences to waits, with 95% intervals:",
            "",
            "| Guests | Median wait | 90th percentile wait |",
            "|---|---|---|",
            *(
                f"| {name} | {change(saved[key]['median'], 'shorter', 'longer')} "
                f"| {change(saved[key]['p90'], 'shorter', 'longer')} |"
                for name, key in (
                    ("Complex returns", "complex"),
                    ("Simple returns", "simple"),
                    ("Everyone", "everyone"),
                )
            ),
            "",
            "Three numbers:",
            "",
            f"- **{saved['complex']['median']['value']:.1f} minutes** off the median wait for "
            f"complex returns, which was {median:.1f} minutes under first come, first served.",
            f"- **{more:.1f} more guests a day** with overbooking, which made the median wait "
            f"{change(over['saved']['everyone']['median'], 'shorter', 'longer')} for everyone.",
            f"- **{race['good_rounds']} of {race['rounds']} races** between {race['parallel']} "
            "parallel requests for one slot ended with exactly one booking.",
        ]
    )


path = ROOT / "README.md"
now = path.read_text()
filled = re.sub(
    r"(<!-- numbers -->\n).*?(\n<!-- /numbers -->)",
    lambda m: m[1] + answer() + m[2],
    now,
    flags=re.S,
)
if "--check" not in sys.argv:
    path.write_text(filled)
elif filled != now:
    sys.exit("README numbers don't match docs/results. Run `make readme`.")
else:
    print("README numbers match docs/results.")
