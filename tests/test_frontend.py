"""The front end on small hand-made logs: a plain on/off plant written here, so the tests share nothing with the simulator."""
import ast
from pathlib import Path

import numpy as np
import pytest

from wpc import frontend

AREA_RES, AREA_SRC = 200.0, 150.0


def plant(days: int = 5, q: float = 200.0, demand: float = 80.0, burst: tuple | None = None, seed: int = 0):
    """One-minute logs of a steady plant with a pump on 3.0-4.5 m. Returns (reservoir, source, [(start, stop), ...])."""
    n = days * 1440
    res, src = np.empty(n), np.empty(n)
    h, s, on, runs, start = 3.5, 3.2, False, [], 0
    for i in range(n):
        res[i], src[i] = h, s
        if not on and h <= 3.0:
            on, start = True, i
        elif on and h >= 4.5:
            on = False
            runs.append((start, i))
        out = demand + (burst[2] if burst and burst[0] <= i < burst[1] else 0.0)
        pumped = q if on else 0.0
        h += (pumped - out) / 60 / AREA_RES
        s += (80.0 - pumped + 60.0 * (3.2 - s)) / 60 / AREA_SRC
    rng = np.random.default_rng(seed)
    noisy = [np.round((x + rng.normal(0, 0.005, n)) * 100) / 100 for x in (res, src)]
    return noisy[0], noisy[1], runs


def within(found: list[dict], runs: list[tuple], tol: int = 3) -> int:
    return sum(any(abs(d["start_min"] - a) <= tol and abs(d["stop_min"] - b) <= tol for d in found) for a, b in runs)


def test_finds_every_run_and_its_flow():
    res, src, runs = plant()
    found = frontend.analyse(res, src, AREA_RES, AREA_SRC)
    assert len(runs) > 8 and len(found) == len(runs) and within(found, runs) == len(runs)
    for d in found:
        assert d["q_whole"] == pytest.approx(200, rel=0.03)
        assert d["q_kink"] == pytest.approx(200, rel=0.05)
        assert d["q_reservoir"] == pytest.approx(200, rel=0.08)
    assert np.median([d["q_kink"] for d in found]) == pytest.approx(200, rel=0.015)


def test_a_clean_run_passes_the_checks():
    res, src, _ = plant()
    found = frontend.analyse(res, src, AREA_RES, AREA_SRC)
    assert sum(not d["checks"] for d in found) >= len(found) - 1


def test_a_burst_is_not_a_pump():
    res, src, runs = plant(burst=(1000, 1120, 70.0))
    assert within(frontend.analyse(res, src, AREA_RES, AREA_SRC), runs) == len(runs)
    assert len(frontend.analyse(res, src, AREA_RES, AREA_SRC)) == len(runs)


def test_a_spike_goes_and_fails_the_run_around_it():
    res, src, runs = plant()
    a, b = runs[3]
    res[a + 40] += 0.3
    assert np.isnan(frontend.clean(res)[a + 40])
    found = frontend.analyse(res, src, AREA_RES, AREA_SRC)
    assert within(found, runs) == len(runs)
    assert "level" in next(d for d in found if abs(d["start_min"] - a) <= 3)["checks"]


def test_a_sensor_step_is_spliced_but_no_event():
    res, src, runs = plant()
    res[3000:] += 0.15
    assert np.nanmax(np.abs(np.diff(frontend.clean(res)))) < frontend.STEP_M
    assert within(frontend.analyse(res, src, AREA_RES, AREA_SRC), runs) == len(runs)


def test_a_stuck_reservoir_sensor_leaves_the_run_to_the_source():
    res, src, runs = plant()
    a, b = runs[3]
    res[a - 60:b + 60] = res[a - 60]
    assert np.isnan(frontend.clean(res)[a])
    found = frontend.analyse(res, src, AREA_RES, AREA_SRC)
    assert within(found, runs) == len(runs)
    hit = next(d for d in found if abs(d["start_min"] - a) <= 3)
    assert not hit["confirmed"] and {"unconfirmed", "level"} <= set(hit["checks"])
    assert hit["q_source"] == pytest.approx(200, rel=0.1)


def test_a_dropout_on_one_sensor_is_the_same():
    res, src, runs = plant()
    a, b = runs[3]
    src[a - 60:b + 60] = np.nan
    found = frontend.analyse(res, src, AREA_RES, AREA_SRC)
    assert within(found, runs) == len(runs)
    assert not next(d for d in found if abs(d["start_min"] - a) <= 3)["confirmed"]


def test_events_pair_up_and_a_lost_partner_gives_no_run():
    e = lambda m, s: frontend.Event(m, s, 200.0, True)
    assert [(a.minute, b.minute) for a, b in frontend.pair_events([e(1, 1), e(2, -1), e(3, 1), e(4, 1), e(5, -1), e(6, -1)])] == [(1, 2), (4, 5)]


def test_each_check_fires():
    good = {"start_min": 100, "stop_min": 300, "confirmed": True, "demand_before": 80.0, "demand_after": 85.0,
            "q_reservoir": 200.0, "q_source": 198.0}
    clear = np.zeros(1000, bool)
    assert frontend.failed_checks(good, clear, [200] * 6) == []
    assert frontend.failed_checks({**good, "demand_after": 120.0}, clear, []) == ["demand"]
    assert frontend.failed_checks({**good, "stop_min": 600}, clear, [200] * 6) == ["length"]
    assert frontend.failed_checks({**good, "stop_min": 600}, clear, [200] * 4) == []   # too few runs to say what is usual
    assert frontend.failed_checks({**good, "q_source": 150.0}, clear, []) == ["cross"]
    assert frontend.failed_checks({**good, "confirmed": False}, clear, []) == ["unconfirmed"]
    dirty = clear.copy()
    dirty[320] = True                          # inside the margin after the stop
    assert frontend.failed_checks(good, dirty, []) == ["level"]


def light(run: dict) -> bool:
    from wpc import reference
    return reference.in_reference(run, "light")


def test_planted_sensor_faults_fail_the_light_check():
    """Study 1b: a spike, a stuck sensor and a dropout around a run each keep it out of the light reference."""
    res, src, runs = plant()
    a, b = runs[3]
    for kind in ("spike", "stuck", "dropout"):
        r, s = res.copy(), src.copy()
        if kind == "spike":
            r[a + 40] += 0.3
        elif kind == "stuck":
            r[a - 60:b + 60] = r[a - 60]
        else:
            s[a - 60:b + 60] = np.nan
        found = frontend.analyse(r, s, AREA_RES, AREA_SRC)
        hit = next(d for d in found if abs(d["start_min"] - a) <= 3)
        assert not light(hit), kind
        assert light(next(d for d in found if abs(d["start_min"] - runs[6][0]) <= 3)), kind    # a run far from the fault stays in


def test_planted_flow_cross_check_failure_fails_the_light_check():
    good = {"start_min": 100, "stop_min": 300, "confirmed": True, "demand_before": 80.0, "demand_after": 85.0,
            "q_reservoir": 200.0, "q_source": 150.0, "q_kink": 175.0, "lift": 1.0}
    run = {**good, "checks": frontend.failed_checks(good, np.zeros(1000, bool), [])}
    assert run["checks"] == ["cross"] and not light(run)


def test_planted_demand_bursts_and_ramps_pass_the_light_check_but_not_the_full_one():
    """A demand burst, or a demand step during a run, trips the demand band; the light check admits it."""
    _, _, runs = plant()
    a, b = runs[1]
    res2, src2, runs2 = plant(burst=(a + 30, b - 30, 100.0))      # demand moves inside one run
    found = frontend.analyse(res2, src2, AREA_RES, AREA_SRC)
    hit = next(d for d in found if abs(d["start_min"] - runs2[1][0]) <= 5)
    assert light(hit)
    good = {"start_min": 100, "stop_min": 300, "confirmed": True, "demand_before": 80.0, "demand_after": 130.0,
            "q_reservoir": 200.0, "q_source": 198.0, "q_kink": 199.0, "lift": 1.0}
    run = {**good, "checks": frontend.failed_checks(good, np.zeros(1000, bool), [])}
    assert run["checks"] == ["demand"] and light(run)
    from wpc import reference
    assert not reference.in_reference(run, True)


def test_suspect_mask_keeps_a_normal_log():
    res, _, _ = plant()
    assert not frontend.suspect_mask(res, frontend.clean(res)).any()


def test_window_slopes_ignore_gaps():
    y = 0.01 * np.arange(200.0)
    y[50:55] = np.nan
    before, after = frontend.window_slopes(y, 15)
    assert before[60] == pytest.approx(0.01) and after[45] == pytest.approx(0.01)
    assert np.isnan(before[3]) and np.isnan(after[-3])


def test_the_front_end_never_touches_the_simulator_or_truth():
    tree = ast.parse(Path(frontend.__file__).read_text())
    names = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    names |= {a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names}
    assert not {"sim", "wpc.sim", "score", "json"} & names
