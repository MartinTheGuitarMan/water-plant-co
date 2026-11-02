"""Pump attribution on hand-made runs: alternation, hidden swaps, wear and a lost step."""
import numpy as np
import pytest

from wpc import attribute, score

HOUR = 360


def make_runs(pumps, flows, seed=0, noise=1.0, lifts=None):
    rng = np.random.default_rng(seed)
    lifts = rng.uniform(-0.5, 2.0, len(pumps)) if lifts is None else lifts
    return [{"start_min": i * HOUR, "stop_min": i * HOUR + 180, "q_kink": flows[p] + rng.normal(0, noise) - 3.0 * lifts[i],
             "lift": float(lifts[i]), "checks": []} for i, p in enumerate(pumps)]


def test_plain_alternation():
    pumps = [i % 2 for i in range(40)]
    assert attribute.attribute(make_runs(pumps, (200.0, 190.0))) == pumps


def test_the_lift_slope_is_found_despite_a_pump_difference():
    pumps = [i % 2 for i in range(40)]
    assert attribute.lift_slope(make_runs(pumps, (200.0, 190.0), noise=0.5)) == pytest.approx(-3.0, abs=0.3)


def test_a_hidden_swap_is_found_and_the_turns_carry_on():
    pumps = [i % 2 for i in range(40)]
    pumps[20] = 1
    assert attribute.attribute(make_runs(pumps, (200.0, 190.0))) == pumps


def test_identical_pumps_fall_back_on_alternation():
    pumps = [i % 2 for i in range(60)]
    assert attribute.attribute(make_runs(pumps, (200.0, 200.0))) == pumps


def test_a_lost_step_is_recovered():
    pumps = [i % 2 for i in range(30)] + [1 - i % 2 for i in range(30)]
    labels = attribute.attribute(make_runs(pumps, (200.0, 190.0)))
    assert labels[:30] == pumps[:30] and labels[36:] == pumps[36:]


def test_wear_on_nearly_equal_pumps_does_not_flip_the_labels():
    pumps = [i % 2 for i in range(120)]
    runs = make_runs(pumps, (200.0, 199.7), noise=1.5)
    for i, r in enumerate(runs):
        if pumps[i] == 0:
            r["q_kink"] -= 30.0 * np.clip((i - 40) / 12, 0, 1)
    labels = attribute.attribute(runs)
    assert sum(a == b for a, b in zip(labels, pumps)) / len(pumps) > 0.9
    assert labels[100:] == pumps[100:]


def test_wear_through_the_other_pump_stays_on_the_worn_pump():
    pumps = [i % 2 for i in range(90)]
    runs = make_runs(pumps, (200.0, 195.0), noise=0.5)
    for i, r in enumerate(runs):
        if pumps[i] == 0:
            r["q_kink"] -= 30.0 * np.clip((i - 40) / 12, 0, 1)   # fast ramp, 15 %
    labels = attribute.attribute(runs)
    assert labels[70:] == pumps[70:]
    assert sum(a != b for a, b in zip(labels, pumps)) <= 6


def test_runs_with_a_failed_level_check_give_no_evidence():
    pumps = [i % 2 for i in range(40)]
    runs = make_runs(pumps, (200.0, 190.0))
    runs[20]["q_kink"] = 400.0
    runs[20]["checks"] = ["level"]
    runs[21]["q_kink"] = np.nan
    assert attribute.attribute(runs) == pumps


def test_m3_takes_the_better_labelling_and_sorts_the_errors():
    day_min = 1440
    pumps = [i % 2 for i in range(60)]
    truth_runs = [{"start_s": i * day_min * 30, "stop_s": i * day_min * 30 + 7200, "pump": p, "swapped": False, "d": 0.0, "open": False}
                  for i, p in enumerate(pumps)]
    truth_runs[50]["pump"], truth_runs[50]["swapped"] = 1 - truth_runs[50]["pump"], True
    truth = {"plant": {"q_design": (200.0, 200.0)}, "runs": truth_runs}
    runs = make_runs(pumps, (200.0, 200.0))
    for r, t in zip(runs, truth_runs):
        r["start_min"], r["stop_min"] = t["start_s"] // 60, t["stop_s"] // 60
    runs = [{**r} for r in runs]
    row = score.attribution_row({**truth, "runs": [{**t, "pump": 1 - t["pump"]} for t in truth_runs]}, runs)
    assert row["n"] == row["right"] + 1 and row["wrong_swapped"] == 1 and row["swapped_found"] == 0
    pooled = score.pool_m3([row])
    assert pooled["m3"] == pytest.approx(row["right"] / row["n"])
    assert pooled["scenarios_small_gap"] == 1 and pooled["m3_large_gap"] is None
