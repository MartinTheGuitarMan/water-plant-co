"""M4, M5 and M6 bookkeeping on hand-made truth and alarm episodes."""
import json
from pathlib import Path

import pytest

from wpc import armscore

DAY = 1440


def truth(worn=1, onset=30.0):
    return {"wear": {"pump": worn, "onset_day": onset}}


REF = {0: {"end_day": 14}, 1: {"end_day": 18}}


def ep(label, day):
    return {"label": label, "start_min": int(day * DAY), "stop_min": int(day * DAY) + 60}


def test_detection_delay_and_false_alarms_on_a_degraded_run():
    pumps = {0: 1, 1: 0}                       # label 0 is true pump 1, the worn one
    row = armscore.judge(truth(), REF, [ep(0, 20), ep(1, 31), ep(0, 34)], pumps, degraded=True)
    assert row["detected"] and row["delay"] == pytest.approx(4.0, abs=1e-3)
    assert row["false"] == 2                   # the worn pump before onset, and the unworn pump
    assert row["first_right"] is False
    assert row["months"] == pytest.approx((63 - 14 + 63 - 18) / 30)


def test_every_alarm_on_a_twin_is_false_and_a_pump_without_reference_misses():
    row = armscore.judge(truth(), REF, [ep(1, 40)], {0: 0, 1: 1}, degraded=False)
    assert row["false"] == 1 and "detected" not in row
    row = armscore.judge(truth(worn=0), {0: None, 1: REF[1]}, [], {0: 0, 1: 1}, degraded=True)
    assert not row["detected"] and not row["worn_has_reference"] and row["no_reference"] == 1


def test_wilson_interval():
    assert armscore.wilson(0, 0) is None
    lo, hi = armscore.wilson(9, 10)
    assert lo == pytest.approx(0.596, abs=1e-3) and hi == pytest.approx(0.982, abs=1e-3)


def test_plant_level_judge_counts_any_alarm_after_onset_and_scores_both_pumps():
    eps = [{"label": None, "start_min": 20 * DAY, "stop_min": 20 * DAY}, {"label": None, "start_min": 35 * DAY, "stop_min": 35 * DAY}]
    row = armscore.judge_plant(truth(onset=30.0), eps, degraded=True)
    assert row["detected"] and row["delay"] == pytest.approx(5.0) and row["false"] == 1
    assert row["months"] == pytest.approx(2 * 49 / 30) and row["first_right"] is None
    assert armscore.judge_plant(truth(), eps, degraded=False)["false"] == 2


def test_b_light_is_an_arm_with_its_own_reference_check():
    assert armscore.ARMS["b_light"] == "light" and armscore.ALARMS["b_light"] is not None
    assert armscore.ARMS["b"] is True and armscore.ARMS["b_unchecked"] is False and armscore.ARMS["c"] is True


STUDY1_DIR = Path(__file__).resolve().parents[1] / "runs" / "night"


def same(a, b) -> bool:
    """Equal, floats to 1e-9 relative."""
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(same(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b))
    if isinstance(a, float) and isinstance(b, float):
        return a == pytest.approx(b, rel=1e-9, abs=1e-12)
    return a == b


@pytest.mark.skipif(not (STUDY1_DIR / "dev-sim-1").is_dir() or not (STUDY1_DIR / "dev-arms-1").is_dir(), reason="study 1 dev output not on this machine")
@pytest.mark.parametrize("seed", [1])
def test_old_arms_reproduce_their_study_1_numbers(seed):
    """Regression: adding b_light changed nothing for (b), (b-unchecked), (c) and (a) on dev seed 1. Exact except the last float digits
    of a fitted slope, which differ between the night host's numeric library and this one (1e-14); against unmodified main on one
    machine the output is byte-identical on seeds 1-5 (JOURNAL 2026-11-14)."""
    stored = json.loads((STUDY1_DIR / f"dev-arms-{seed}" / "arms.json").read_text())["pairs"]
    sim = STUDY1_DIR / f"dev-sim-{seed}"
    for name in sorted(stored):
        fresh = armscore.score_pair(sim / name)
        for kind in ("degraded", "twin"):
            for arm in ("b", "b_unchecked", "c", "a"):
                assert same(fresh[kind]["arms"][arm], stored[name][kind]["arms"][arm]), (name, kind, arm)
            assert {k: v for k, v in fresh[kind].items() if k != "arms"} == {k: v for k, v in stored[name][kind].items() if k != "arms"}
