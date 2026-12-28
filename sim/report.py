"""Runs the policy study and writes docs/POLICY_REPORT.md, its chart and policy.json."""

from __future__ import annotations

from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from app.config import ROOT
from app.models import CertLevel
from scripts.results import save
from sim.clinic import run_day
from sim.generate import Params, load_params, overbooked_slots, simulated_day
from sim.policies import POLICIES

Array = np.ndarray[Any, np.dtype[Any]]
GROUPS = ("everyone", "simple", "complex")


def simulate(params: Params) -> dict[str, dict[str, Any]]:
    """For each policy: one row per guest (day, wait, complex), and one row per day."""
    crew = [CertLevel(name) for name, count in params["preparers"].items() for _ in range(count)]
    closing = params["day"]["minutes"]
    raw: dict[str, dict[str, Any]] = {p.key: {"guests": [], "days": []} for p in POLICIES}
    for day in range(params["study"]["days"]):
        guests, extra = simulated_day(params, day)
        for policy in POLICIES:
            todays = guests + extra if policy.overbook else guests
            result = run_day(todays, crew, policy.order)
            raw[policy.key]["guests"] += [
                (day, wait, guest.needed_cert is CertLevel.ADVANCED)
                for guest, wait in zip(result.guests, result.waits, strict=True)
            ]
            open_until = max(closing, result.finished)
            raw[policy.key]["days"].append(
                (
                    len(todays),
                    sum(open_until - busy for busy in result.busy),
                    max(0.0, result.finished - closing),
                )
            )
    return {
        key: {"guests": np.array(rows["guests"]), "days": np.array(rows["days"])}
        for key, rows in raw.items()
    }


def _in_group(guests: Array, group: str) -> Array:
    if group == "everyone":
        return guests
    rows: Array = guests[guests[:, 2] == (group == "complex")]
    return rows


def summarize(raw: dict[str, dict[str, Any]], params: Params) -> dict[str, Any]:
    """Point values and 95% intervals. Whole days are redrawn, the same days for every policy."""
    days, resamples = params["study"]["days"], params["study"]["resamples"]
    rng = np.random.default_rng(params["seed"])
    draws = rng.integers(0, days, (resamples, days))
    stats = {"median": 50, "p90": 90}

    points: dict[tuple[str, ...], float] = {}
    boots: dict[tuple[str, ...], Array] = {}
    for policy, rows in raw.items():
        for group in GROUPS:
            guests = _in_group(rows["guests"], group)
            by_day = [guests[guests[:, 0] == d, 1] for d in range(days)]
            redrawn = np.array(
                [
                    np.percentile(np.concatenate([by_day[d] for d in draw]), list(stats.values()))
                    for draw in draws
                ]
            )
            for i, (stat, q) in enumerate(stats.items()):
                points[policy, group, stat] = float(np.percentile(guests[:, 1], q))
                boots[policy, group, stat] = redrawn[:, i]
        for i, stat in enumerate(("guests_per_day", "idle_minutes", "overrun_minutes")):
            points[policy, "day", stat] = float(rows["days"][:, i].mean())
            boots[policy, "day", stat] = rows["days"][:, i][draws].mean(axis=1)

    def entry(value: float, boot: Array) -> dict[str, float]:
        low, high = np.percentile(boot, [2.5, 97.5])
        return {"value": round(value, 1), "low": round(low, 1), "high": round(high, 1)}

    base = POLICIES[0].key
    table: dict[str, Any] = {}
    for policy in raw:
        table[policy] = {"wait": {}, "saved": {}, "day": {}}
        for key, value in points.items():
            if key[0] != policy:
                continue
            _, group, stat = key
            if group == "day":
                table[policy]["day"][stat] = entry(value, boots[key])
                continue
            table[policy]["wait"].setdefault(group, {})[stat] = entry(value, boots[key])
            if policy != base:
                other = (base, group, stat)
                table[policy]["saved"].setdefault(group, {})[stat] = entry(
                    points[other] - value, boots[other] - boots[key]
                )
    return table


def chart(table: dict[str, Any]) -> None:
    colors = {"median": "#0b5d46", "p90": "#b45309"}
    names = {"median": "Median", "p90": "90th percentile"}
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.4), sharex=True, sharey=True, layout="tight")
    for axis, group in zip(axes, GROUPS, strict=True):
        for row, policy in enumerate(POLICIES):
            for offset, stat in ((-0.13, "median"), (0.13, "p90")):
                e = table[policy.key]["wait"][group][stat]
                axis.plot([e["low"], e["high"]], [row + offset] * 2, color=colors[stat], lw=2)
                axis.plot(e["value"], row + offset, "o", color=colors[stat], ms=7)
                axis.annotate(
                    f"{e['value']:.0f}",
                    (e["high"], row + offset),
                    xytext=(6, 0),
                    textcoords="offset points",
                    va="center",
                    fontsize=9,
                )
        title = {"everyone": "All guests", "simple": "Simple returns", "complex": "Complex returns"}
        axis.set_title(title[group], loc="left", fontsize=11)
        axis.spines[["top", "right", "left"]].set_visible(False)
        axis.tick_params(axis="y", length=0)
        axis.grid(axis="x", color="#e2e6ea")
        axis.set_axisbelow(True)
    axes[0].set_yticks(
        range(3), ["First come,\nfirst served", "Cert-aware", "Cert-aware,\noverbooked"]
    )
    axes[0].invert_yaxis()
    axes[0].set_xlim(left=0)
    axes[1].set_xlabel("Minutes waited, with 95% intervals")
    handles = [Line2D([], [], color=colors[s], marker="o", lw=2, label=names[s]) for s in names]
    axes[1].legend(handles=handles, frameon=False, fontsize=9, loc="center right")
    fig.savefig(ROOT / "docs" / "results" / "policy.png", dpi=150)


def spread(e: dict[str, float]) -> str:
    return f"{e['value']:.1f} ({e['low']:.1f} to {e['high']:.1f})"


def assumptions(params: Params) -> list[str]:
    a, w, r = params["appointments"], params["walk_ins"], params["returns"]
    minutes = r["service_minutes"]
    waves = w["waves"]
    return [
        f"The clinic is open {params['day']['minutes'] // 60} hours, with "
        f"{params['preparers']['BASIC']} Basic and {params['preparers']['ADVANCED']} Advanced "
        "preparers. Everyone who gets in is seen, even after closing.",
        f"{a['per_slot'] * a['slots']} appointments a day, {a['per_slot']} at a time every "
        f"{a['slot_minutes']} minutes. {a['no_show']:.0%} don't show up.",
        f"About {w['mean']} walk-ins a day: {waves['door']['share']:.0%} soon after the doors "
        f"open, {waves['midday']['share']:.0%} around midday, and the rest at any time.",
        f"{r['complex_share']:.0%} of returns are complex and need an Advanced preparer.",
        f"A simple return takes {minutes['SIMPLE']['mean']} minutes on average and a complex one "
        f"{minutes['COMPLEX']['mean']}, with a wide spread.",
        f"Overbooking adds {len(overbooked_slots(params))} appointments a day, enough to replace "
        "the expected no-shows.",
        "Appointments and walk-ins share one queue, and a wait starts at check-in.",
        "The quality review after preparation isn't modeled.",
    ]


def write_report(table: dict[str, Any], params: Params, assumed: list[str]) -> None:
    days = params["study"]["days"]
    lines = [
        "# Policy report",
        "",
        f"How long do guests wait under each queue policy? These are results in this model, from "
        f"{days} simulated days. They aren't measurements of a real clinic.",
        "",
        "![Waits by policy](results/policy.png)",
        "",
        "## Waits in minutes, with 95% intervals",
        "",
        "| Policy | Guests | Median | 90th percentile |",
        "|---|---|---|---|",
    ]
    for policy in POLICIES:
        for group in GROUPS:
            w = table[policy.key]["wait"][group]
            lines.append(
                f"| {policy.name} | {group.capitalize()} | {spread(w['median'])} "
                f"| {spread(w['p90'])} |"
            )
    lines += [
        "",
        "## Minutes saved compared with first come, first served",
        "",
        "Every policy saw the same days, so luck between days cancels out. A negative number "
        "means a longer wait.",
        "",
        "| Policy | Guests | Median | 90th percentile |",
        "|---|---|---|---|",
    ]
    for policy in POLICIES[1:]:
        for group in GROUPS:
            s = table[policy.key]["saved"][group]
            lines.append(
                f"| {policy.name} | {group.capitalize()} | {spread(s['median'])} "
                f"| {spread(s['p90'])} |"
            )
    lines += [
        "",
        "## The day as a whole",
        "",
        "| Policy | Guests seen | Preparer idle minutes, all together | Minutes past closing |",
        "|---|---|---|---|",
    ]
    for policy in POLICIES:
        d = table[policy.key]["day"]
        lines.append(
            f"| {policy.name} | {spread(d['guests_per_day'])} | {spread(d['idle_minutes'])} "
            f"| {spread(d['overrun_minutes'])} |"
        )
    lines += [
        "",
        "## Assumptions",
        "",
        *(f"- {line}" for line in assumed),
        "",
        "All of them can be changed in `sim/params.yaml`. Then run `make simulate`.",
        "",
        "## How the intervals work",
        "",
        f"Whole days are redrawn {params['study']['resamples']:,} times, the same days for every "
        "policy. The interval covers the middle 95% of the results. It shows luck between "
        "simulated days. It doesn't cover whether the assumptions are right.",
    ]
    (ROOT / "docs" / "POLICY_REPORT.md").write_text("\n".join(lines) + "\n")


def main() -> None:
    params = load_params()
    table = summarize(simulate(params), params)
    assumed = assumptions(params)
    save(
        "policy",
        "make simulate",
        {
            "days": params["study"]["days"],
            "names": {p.key: p.name for p in POLICIES},
            "assumptions": assumed,
            "policies": table,
        },
    )
    chart(table)
    write_report(table, params, assumed)
    print("Saved docs/POLICY_REPORT.md")


if __name__ == "__main__":
    main()
