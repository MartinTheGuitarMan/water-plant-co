"""Arm (b) on hand-made runs: the window and its extension, the frozen fit, the deficit and the alarm episodes."""
import pytest

from wpc import reference

DAY = 1440


def make_runs(n_days=60, per_day=4, flows=(200.0, 190.0), slope=-3.0, wear=None):
    """Alternating runs, lift cycling over 0-2 m; wear = (label, start day, loss)."""
    runs, labels = [], []
    for i in range(n_days * per_day):
        lab, start = i % 2, i * DAY // per_day
        lift = (i % 5) * 0.5
        q = flows[lab] + slope * lift
        if wear and lab == wear[0] and start >= wear[1] * DAY:
            q *= 1 - wear[2]
        runs.append({"start_min": start, "stop_min": start + 120, "q_kink": q, "lift": lift, "checks": []})
        labels.append(lab)
    return runs, labels


def test_reference_closes_at_day_14_and_fits_flow_against_lift():
    runs, labels = make_runs()
    ref = reference.build(runs, labels)
    assert ref[0]["end_day"] == ref[1]["end_day"] == 14
    assert ref[0]["slope"] == pytest.approx(-3.0)
    assert (ref[0]["q0"], ref[1]["q0"]) == pytest.approx((200.0, 190.0))


def test_window_extends_until_eight_accepted_runs_or_gives_no_reference():
    runs, labels = make_runs()
    for r, lab in zip(runs, labels):
        if r["stop_min"] <= 16 * DAY and lab == 0:
            r["checks"] = ["demand"]
    ref = reference.build(runs, labels)
    assert ref[0]["end_day"] == 20 and ref[1]["end_day"] == 14
    for r, lab in zip(runs, labels):
        if r["stop_min"] <= 22 * DAY and lab == 1:
            r["checks"] = ["level"]
    assert reference.build(runs, labels)[1] is None
    assert reference.build(runs, labels, checked=False)[1]["end_day"] == 14


def test_unchecked_reference_takes_faulty_runs():
    runs, labels = make_runs()
    for r, lab in zip(runs, labels):
        if lab == 0 and r["stop_min"] <= 8 * DAY:     # 16 of the pump's 28 window runs: more than the median can shrug off
            r["q_kink"], r["checks"] = r["q_kink"] - 30.0, ["demand"]
    assert reference.build(runs, labels)[0]["q0"] == pytest.approx(200.0)
    assert reference.build(runs, labels, checked=False)[0]["q0"] < 200.0


def test_healthy_pumps_raise_no_alarm_and_wear_does_on_the_worn_pump():
    runs, labels = make_runs()
    ref = reference.build(runs, labels)
    assert reference.alarms(reference.deficits(runs, labels, ref)) == []
    runs, labels = make_runs(wear=(1, 30, 0.10))
    episodes = reference.alarms(reference.deficits(runs, labels, reference.build(runs, labels)))
    assert len(episodes) == 1 and episodes[0]["label"] == 1
    assert 30 * DAY <= episodes[0]["start_min"] <= 33 * DAY


def test_deficits_skip_untrusted_runs_and_runs_inside_the_window():
    runs, labels = make_runs()
    ref = reference.build(runs, labels)
    runs[100]["checks"] = ["level"]
    series = reference.deficits(runs, labels, ref)
    assert all(m >= 14 * DAY for _, m, _ in series)
    assert runs[100]["start_min"] not in [m for _, m, _ in series]
    assert all(d == pytest.approx(0.0, abs=1e-9) for _, _, d in series)


def test_an_episode_ends_when_the_median_drops():
    series = [(0, i, d) for i, d in enumerate([0.0] * 5 + [0.1] * 5 + [0.0] * 5 + [0.1] * 5)]
    episodes = reference.alarms(series, threshold=0.05, persist=3)
    assert [e["start_min"] for e in episodes] == [6, 16]
    assert [e["stop_min"] for e in episodes] == [10, 19]


def test_pump_vs_pump_names_the_worn_pump_and_ignores_a_shift_on_both():
    runs, labels = make_runs(wear=(1, 30, 0.10))
    ref = reference.build(runs, labels)
    episodes = reference.relative_alarms(reference.deficits(runs, labels, ref))
    assert len(episodes) == 1 and episodes[0]["label"] == 1
    runs, labels = make_runs()
    for r in runs:
        if r["start_min"] >= 30 * DAY:
            r["q_kink"] *= 0.9          # a leak or demand growth moving both pumps alike
    ref = reference.build(runs, labels)
    series = reference.deficits(runs, labels, ref)
    assert reference.alarms(series) and reference.relative_alarms(series) == []


def test_light_check_reads_only_the_three_sensor_screens():
    ok = {"q_kink": 200.0, "lift": 1.0}
    for flags in ([], ["demand"], ["length"], ["demand", "length"]):
        assert reference.in_reference({**ok, "checks": flags}, "light")
    for flags in (["level"], ["unconfirmed"], ["cross"], ["demand", "cross"], ["length", "level"]):
        assert not reference.in_reference({**ok, "checks": flags}, "light")
    assert not reference.in_reference({"q_kink": float("nan"), "lift": 1.0, "checks": []}, "light")
    assert not reference.in_reference({**ok, "checks": ["demand"]}, True) and reference.in_reference({**ok, "checks": ["level"]}, False)


def test_light_reference_is_not_starved_by_demand_but_rejects_a_faulty_window():
    runs, labels = make_runs()
    for r, lab in zip(runs, labels):
        if lab == 0 and r["stop_min"] <= 14 * DAY:
            r["checks"] = ["demand"]                      # pump 0 loses its whole window to the demand band
    assert reference.build(runs, labels, True)[0]["end_day"] > 14
    assert reference.build(runs, labels, "light")[0]["end_day"] == 14
    runs, labels = make_runs()
    for r, lab in zip(runs, labels):
        if lab == 0 and r["stop_min"] <= 8 * DAY:
            r["q_kink"], r["checks"] = r["q_kink"] - 30.0, ["cross"]     # a sensor fault, as in test_unchecked_reference_takes_faulty_runs
    assert reference.build(runs, labels, "light")[0]["q0"] == pytest.approx(200.0)
    assert reference.build(runs, labels, False)[0]["q0"] < 200.0
