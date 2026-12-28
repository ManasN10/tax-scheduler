import numpy as np
import pytest

from app.models import CertLevel, QueuePolicy
from sim.clinic import run_day
from sim.generate import Guest, load_params, overbooked_slots, simulated_day
from sim.report import simulate, summarize

BASIC, ADVANCED = CertLevel.BASIC, CertLevel.ADVANCED


@pytest.mark.parametrize("load", [0.5, 0.7])
def test_one_station_matches_the_textbook_queue(load):
    """M/M/1: the average wait before service is load / (service rate - arrival rate)."""
    rng = np.random.default_rng(1)
    waits = []
    for _ in range(4):
        n = 150_000
        arrived = np.cumsum(rng.exponential(1 / load, n))
        service = rng.exponential(1, n)
        guests = [Guest(a, BASIC, s, False) for a, s in zip(arrived, service, strict=True)]
        waits.append(np.mean(run_day(guests, [BASIC], QueuePolicy.FIRST_COME).waits))
    assert np.mean(waits) == pytest.approx(load / (1 - load), rel=0.03)


def test_advanced_preparer_takes_the_complex_return_first():
    line = [
        Guest(0, ADVANCED, 10, False),
        Guest(1, BASIC, 10, False),
        Guest(2, ADVANCED, 10, False),
    ]
    called = run_day(line, [ADVANCED], QueuePolicy.CERT_AWARE).guests
    assert [g.arrived for g in called] == [0, 2, 1]
    called = run_day(line, [ADVANCED], QueuePolicy.FIRST_COME).guests
    assert [g.arrived for g in called] == [0, 1, 2]


def test_basic_preparer_never_takes_a_complex_return():
    guests, _ = simulated_day(load_params(), 0)
    simple = [g for g in guests if g.needed_cert is BASIC]
    assert len(run_day(guests, [BASIC], QueuePolicy.FIRST_COME).guests) == len(simple)


def test_a_day_is_the_same_every_time_and_everyone_is_seen():
    params = load_params()
    for day in range(20):
        guests, extra = simulated_day(params, day)
        assert (guests, extra) == simulated_day(params, day)
        assert len(extra) <= len(overbooked_slots(params))
        for policy in QueuePolicy:
            result = run_day(guests, [BASIC, ADVANCED], policy)
            assert sorted(g.arrived for g in result.guests) == sorted(g.arrived for g in guests)
            assert min(result.waits) >= 0


def test_summary_is_paired_and_intervals_hold_the_value():
    params = {**load_params(), "study": {"days": 20, "resamples": 200}}
    table = summarize(simulate(params), params)
    first, aware = table["first_come"], table["cert_aware"]
    for group in ("everyone", "simple", "complex"):
        for stat in ("median", "p90"):
            saved = aware["saved"][group][stat]
            difference = first["wait"][group][stat]["value"] - aware["wait"][group][stat]["value"]
            assert saved["value"] == pytest.approx(difference, abs=0.11)
            assert saved["low"] <= saved["value"] <= saved["high"]
