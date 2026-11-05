"""M4, M5 and M6 bookkeeping on hand-made truth and alarm episodes."""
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
