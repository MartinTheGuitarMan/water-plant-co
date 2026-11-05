"""Arm (a): fill-time deviations and plant-level alarms on hand-made runs."""
import pytest

from wpc import adaptive

DAY = 1440


def run(day, length, confirmed=True):
    return {"start_min": int(day * DAY), "stop_min": int(day * DAY) + length, "confirmed": confirmed}


def test_deviation_is_against_the_baseline_before_the_run():
    runs = [run(1, 100), run(15, 110), run(16, 110, confirmed=False), run(17, 100)]
    series = adaptive.fill_series(runs, alpha=0.5)
    assert len(series) == 2
    assert series[0][1] == pytest.approx(0.10)             # baseline 100
    assert series[1][1] == pytest.approx(100 / 105 - 1)    # baseline moved to 105 by the 110 run


def test_slow_wear_is_adapted_away_but_a_step_alarms():
    slow = [(i * 100, 0.01 * (i % 2)) for i in range(40)]
    assert adaptive.alarms(slow, 0.05, 5) == []
    step = [(i * 100, 0.0 if i < 10 else 0.2) for i in range(20)]
    eps = adaptive.alarms(step, 0.05, 3)
    assert len(eps) == 1 and eps[0]["start_min"] == 1100


def test_episode_closes_when_the_median_drops():
    s = [(i, 0.2 if i < 5 else 0.0) for i in range(12)]
    assert len(adaptive.alarms(s, 0.05, 3)) == 1
