import json
import sys

import numpy as np
import pytest

from wpc import sim
from wpc.night import parse_queue
from wpc.sim import CONDITIONS, DT_H, Plant, flow, simulate


@pytest.fixture(scope="module")
def pair():
    return simulate(1, CONDITIONS.index((0.20, 3)), days=40)


def plain_plant(**kw) -> Plant:
    base = dict(q_design=(200.0, 200.0), k=(13 / 200**2,) * 2, r=6 / 200**2, friction_at_200=6.0, area_reservoir=200.0,
                area_source=150.0, source_setpoint=3.25, reservoir_start=3.5)
    return Plant(**{**base, **kw})


def run_plant(p, days=3, demand=80.0, swaps=None):
    n = days * 86400 // sim.STEP_S
    swaps = np.ones(sim.MAX_STARTS) if swaps is None else swaps
    return sim.integrate(p, demand, np.full(n, demand), np.zeros(n), 0, swaps)


def test_pump_delivers_its_design_flow_at_the_design_head():
    p = plain_plant()
    q = flow(sim.H0 - 41.0, p.r, p.k[0])
    assert q == pytest.approx(200.0)                                    # system curve: 41 + 6 = 47 m at 200 m³/h
    assert sim.H0 - p.k[0] * q**2 == pytest.approx(sim.H_DESIGN)


def test_d_is_the_flow_loss_at_equal_head_and_the_loss_at_the_operating_point_is_smaller():
    p = plain_plant()
    assert flow(19.0, 0.0, p.k[0], 0.2) / flow(19.0, 0.0, p.k[0]) == pytest.approx(0.8)
    loss = 1 - flow(19.0, p.r, p.k[0], 0.2) / flow(19.0, p.r, p.k[0])
    assert 0.1 < loss < 0.2


def test_wear_is_zero_until_onset_then_ramps_and_stays():
    d = sim.wear_curve(np.array([0.0, 25.0, 26.5, 28.0, 60.0]), 25.0, 3, 0.2)
    assert d == pytest.approx([0.0, 0.0, 0.1, 0.2, 0.2])


def test_plant_draws_stay_in_their_preregistered_ranges():
    for seed in range(1, 6):
        for condition in range(len(CONDITIONS)):
            p = sim.draw_plant(sim.draw_streams(seed, condition, 0)["plant"])
            assert 190 <= p.q_design[0] <= 210 and 0.97 <= p.q_design[1] / p.q_design[0] <= 1.03
            assert 180 <= p.area_reservoir <= 220 and 130 <= p.area_source <= 170 and 3.0 <= p.source_setpoint <= 3.5
            assert 4 <= p.friction_at_200 <= 8


def test_demand_shape_has_the_preregistered_peak_night_and_mean():
    week = np.arange(0, 7 * 24, 0.01)
    shape = sim.demand_shape(week)
    assert shape.max() == pytest.approx(1.6, abs=1e-3) and shape.min() == pytest.approx(0.4, abs=1e-3)
    assert shape.mean() == pytest.approx(1.0, abs=0.01)
    assert sim.demand_shape(np.array([7.0]))[0] == pytest.approx(1.6)            # Monday
    assert sim.demand_shape(np.array([5 * 24 + 9.0]))[0] == pytest.approx(1.6)   # Saturday, two hours later


def test_demand_noise_has_the_preregistered_size_and_correlation():
    x = sim.ar1(np.random.default_rng(1), 1_000_000, 0.08, 3600)
    assert x.std() == pytest.approx(0.08, rel=0.1)
    lag = int(3600 / sim.STEP_S)
    assert np.corrcoef(x[:-lag], x[lag:])[0, 1] == pytest.approx(np.exp(-1), abs=0.1)


def test_bursts_and_leak_enter_the_outflow_on_top_of_demand():
    seen = {"burst": False, "leak": False}
    for seed in range(1, 6):
        for condition in range(len(CONDITIONS)):
            out, info = sim.draw_demand(sim.draw_streams(seed, condition, 0), 63)
            if info["growth"]["on"]:
                continue
            t_h = np.arange(len(out)) * DT_H
            noise = sim.ar1(sim.draw_streams(seed, condition, 0)["demand"], len(out), 0.08, 3600)
            extra = out - info["mean"] * sim.demand_shape(t_h) * (1 + noise)
            leak = info["leak"]["rate"] if info["leak"]["on"] else 0.0
            assert extra[-1] == pytest.approx(leak if info["leak"]["day"] < 63 else 0.0, abs=1e-6) or info["bursts"]
            assert extra[0] == pytest.approx(0.0, abs=1e-9) or info["bursts"]
            seen["leak"] |= info["leak"]["on"]
            for b in info["bursts"]:
                mid = int((b["start_h"] + b["hours"] / 2) / DT_H)
                assert extra[mid] >= b["rate"] - 1e-9
                seen["burst"] = True
    assert all(seen.values())


def test_control_fills_between_the_setpoints_and_duty_alternates():
    r = run_plant(plain_plant())
    assert r["reservoir"].min() == pytest.approx(sim.START_M, abs=0.01)
    assert r["reservoir"].max() == pytest.approx(sim.STOP_M, abs=0.01)
    pumps = [run["pump"] for run in r["runs"]]
    assert len(pumps) >= 4 and pumps == [i % 2 for i in range(len(pumps))]


def test_a_hidden_swap_starts_the_other_pump_and_alternation_carries_on():
    swaps = np.ones(sim.MAX_STARTS)
    swaps[1] = 0.0
    runs = run_plant(plain_plant(), swaps=swaps)["runs"]
    assert [run["pump"] for run in runs[:4]] == [0, 0, 0, 1]
    assert [run["swapped"] for run in runs[:3]] == [False, True, False]


def test_water_balance_holds_and_a_broken_one_voids_the_scenario(pair):
    degraded, twin = pair
    assert degraded["balance"] < sim.BALANCE_LIMIT and twin["balance"] < sim.BALANCE_LIMIT
    assert sim.void_reason(twin) is None
    assert sim.void_reason({**twin, "balance": 1e-5}) == "water balance"


@pytest.mark.parametrize("change, reason", [
    (dict(source_true=np.array([1.0, 0.0])), "source ran dry"),
    (dict(source_true=np.array([1.0, 5.0])), "source spilled"),
    (dict(reservoir_true=np.array([1.0, 0.0])), "reservoir ran dry"),
])
def test_a_tank_out_of_bounds_voids_the_scenario(pair, change, reason):
    assert sim.void_reason({**pair[1], **change}) == reason


def test_twin_matches_the_degraded_run_up_to_onset_then_they_part(pair):
    degraded, twin = pair
    onset = degraded["wear"]["onset_day"]
    first = int(onset * 1440)
    both = lambda a, b: np.array_equal(a, b, equal_nan=True)
    assert both(degraded["reservoir"][:first], twin["reservoir"][:first])
    assert both(degraded["source"][:first], twin["source"][:first])
    assert not both(degraded["reservoir"][first:], twin["reservoir"][first:])
    assert degraded["levels_sha256"] != twin["levels_sha256"]
    assert degraded["faults"] == twin["faults"]
    assert twin["wear"]["final"] == 0.0 and degraded["wear"]["final"] == 0.20


def test_worn_runs_log_d_and_a_smaller_flow_loss(pair):
    degraded, twin = pair
    last = [r for r in degraded["runs"] if r["pump"] == degraded["wear"]["pump"]][-1]
    assert last["d"] == pytest.approx(0.20)
    assert 0.1 < last["flow_loss"] < 0.20
    assert all(r["d"] == 0.0 for r in twin["runs"])


def test_same_seed_gives_the_same_scenario_and_conditions_differ(pair):
    again = simulate(1, CONDITIONS.index((0.20, 3)), days=40)
    assert again[0]["runs"] == pair[0]["runs"] and again[0]["faults"] == pair[0]["faults"]
    assert again[0]["levels_sha256"] == pair[0]["levels_sha256"]
    assert sim.draw_plant(sim.draw_streams(1, 0, 0)["plant"]) != sim.draw_plant(sim.draw_streams(1, 1, 0)["plant"])


def test_a_void_redraws_from_the_next_sub_seed_and_is_logged(monkeypatch):
    real, calls = sim.void_reason, []

    def void_first_pair(result):
        calls.append(1)
        return "source ran dry" if len(calls) == 1 else real(result)

    monkeypatch.setattr(sim, "void_reason", void_first_pair)
    degraded, _ = simulate(1, 0, days=2)
    assert degraded["voids"] == [{"attempt": 0, "reasons": ["degraded: source ran dry"]}]
    assert degraded["plant"] == sim.draw_plant(sim.draw_streams(1, 0, 1)["plant"])


def flat(minutes=2000, level=3.0):
    return np.full(minutes, level), np.zeros(minutes)


def fault(kind, start=100, minutes=0, size=0.0):
    return {"kind": kind, "start_min": start, "minutes": minutes, "size": size, "forced": False}


def test_sensor_logs_in_1_cm_steps_with_the_preregistered_noise():
    level = np.full(100_000, 3.003)
    y = sim.sensor_log(level, np.random.default_rng(1).normal(0, sim.NOISE_SD_M, 100_000), [])
    assert np.allclose(y * 100, np.round(y * 100), atol=1e-9)
    assert 0.004 < y.std() < 0.008 and y.mean() == pytest.approx(3.003, abs=0.001)


def test_spike_hits_one_sample():
    y = sim.sensor_log(*flat(), [fault("spike", size=0.3, minutes=1)])
    assert y[100] == pytest.approx(3.3) and y[99] == y[101] == 3.0


def test_stuck_holds_the_value_while_the_level_moves():
    level = np.linspace(3.0, 4.0, 2000)
    y = sim.sensor_log(level, np.zeros(2000), [fault("stuck", minutes=120)])
    assert np.all(y[100:220] == y[100]) and y[220] > y[219]


def test_drift_grows_at_half_a_centimetre_an_hour_then_clears():
    y = sim.sensor_log(*flat(), [fault("drift", minutes=1440, size=0.005)])
    assert y[100 + 720] == pytest.approx(3.06) and y[100 + 1440] == 3.0


def test_step_is_permanent():
    y = sim.sensor_log(*flat(), [fault("step", size=-0.1)])
    assert y[99] == 3.0 and np.all(y[100:] == pytest.approx(2.9))


def test_dropout_leaves_a_gap():
    y = sim.sensor_log(*flat(), [fault("dropout", minutes=60)])
    assert np.isnan(y[100:160]).all() and not np.isnan(y[99]) and not np.isnan(y[160])


def test_faults_come_at_one_per_ten_days_and_cover_every_kind():
    faults = [f for s in range(2000) for f in sim.draw_faults(np.random.default_rng(s), 63)]
    assert len(faults) / 2000 == pytest.approx(6.3, rel=0.05)
    assert {f["kind"] for f in faults} == set(sim.FAULT_KINDS)
    assert all(abs(f["size"]) >= 0.05 for f in faults if f["kind"] == "step")
    assert all(0.10 <= abs(f["size"]) <= 0.50 for f in faults if f["kind"] == "spike")


def test_a_forced_fault_falls_in_days_1_to_14():
    for s in range(200):
        forced = [f for f in sim.draw_faults(np.random.default_rng(s), 63, True) if f["forced"]]
        assert len(forced) == 1 and forced[0]["start_min"] < 14 * 1440


def test_forced_faults_appear_in_half_the_scenarios_on_one_sensor():
    hits = 0
    for seed in range(1, 6):
        for condition in range(len(CONDITIONS)):
            s = sim.draw_sensors(sim.draw_streams(seed, condition, 0), 1440, 63)
            flagged = [f for k in ("reservoir", "source") for f in s[k]["faults"] if f["forced"]]
            assert len(flagged) == int(s["forced_fault"])
            hits += s["forced_fault"]
    assert 5 <= hits <= 25


def test_the_run_writes_levels_the_analysis_may_see_and_keeps_truth_apart(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["wpc.sim", "--seed", "1", "--out", str(tmp_path), "--days", "2"])
    sim.main()
    folder = tmp_path / "d20-r14" / "twin"
    with np.load(folder / "levels.npz") as z:
        assert set(z.files) == {"reservoir_m", "source_m", "area_reservoir_m2", "area_source_m2"}
        res, src = z["reservoir_m"], z["source_m"]
    truth = json.loads((folder / "truth.json").read_text())
    assert len(res) == 2 * 1440
    assert truth["levels_sha256"] == sim.levels_hash(res, src)
    assert truth["wear"]["final"] == 0.0 and truth["condition"] == {"d": 0.2, "ramp_days": 14}
    summary = json.loads((tmp_path / "summary.json").read_text())
    assert len(summary["scenarios"]) == 12


def test_the_default_queue_holds_every_dev_seed_and_no_locked_one():
    items = parse_queue(open("config/default-queue.txt").read())
    for module in ("wpc.sim", "wpc.score", "wpc.armscore"):
        assert sorted(i.seed for i in items if i.module == module) == [1, 2, 3, 4, 5]
    assert {i.module for i in items} == {"wpc.sim", "wpc.score", "wpc.armscore"}
    assert [i.module for i in items if i.seed == 1] == ["wpc.sim", "wpc.score", "wpc.armscore"]   # levels exist before they are scored
