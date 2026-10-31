"""Plant simulator for study 1 with ground truth (docs/success-criteria.md, section 1). Owns event time and the truth log.

    python -m wpc.sim --seed 1 --out runs/dev-sim-1 [--days 63]

Writes <out>/<condition>/{degraded,twin}/levels.npz (the two logged level series and the two tank areas, all the analysis gets),
truth.json next to each, and <out>/summary.json.
Every number marked "not pre-registered" is a simulator detail the pre-registration left open; the analysis never sees any of them.
"""
import argparse
import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from scipy.signal import lfilter

DAYS = 63
STEP_S = 10
SAMPLE_STEPS = 6          # one logged sample per 60 s
DT_H = STEP_S / 3600
CONDITIONS = tuple((d, ramp) for d in (0.05, 0.10, 0.20) for ramp in (3, 14))

START_M, STOP_M = 3.00, 4.50
SWAP_P = 0.05
H_GEO, H0, H_DESIGN = 40.0, 60.0, 47.0
SOURCE_HEIGHT_M = 5.0
INFLOW_GAIN = 80.0        # m³/h per m, not pre-registered
INFLOW_MAX = 250.0        # m³/h, not pre-registered
INFLOW_RATE = 60.0        # m³/h per hour, not pre-registered
BALANCE_LIMIT = 1e-6
NOISE_SD_M = 0.005
FAULT_KINDS = ("spike", "stuck", "drift", "step", "dropout")
MAX_STARTS = 5000
MAX_ATTEMPTS = 20
STREAMS = ("plant", "demand", "bursts", "nuisance", "swaps", "wear", "sensor_reservoir", "sensor_source")

# (hour, factor) of the day; the midday dip makes the weekday mean 1, a weekend day comes out about 1 % above it.
WEEKDAY = ((0, 0.70), (3.5, 0.40), (7, 1.60), (13, 0.5375), (19, 1.60), (24, 0.70))
WEEKEND = ((0, 0.70), (3.5, 0.40), (9, 1.60), (14, 0.5375), (19, 1.60), (24, 0.70))


@dataclass(frozen=True)
class Plant:
    q_design: tuple[float, float]
    k: tuple[float, float]
    r: float
    friction_at_200: float
    area_reservoir: float
    area_source: float
    source_setpoint: float
    reservoir_start: float


def draw_plant(rng: np.random.Generator) -> Plant:
    q1 = float(rng.uniform(190, 210))
    q2 = q1 * float(rng.uniform(0.97, 1.03))
    friction = float(rng.uniform(4, 8))
    lift = H0 - H_DESIGN
    return Plant(
        q_design=(q1, q2),
        k=(lift / q1**2, lift / q2**2),
        r=friction / 200**2,
        friction_at_200=friction,
        area_reservoir=float(rng.uniform(180, 220)),
        area_source=float(rng.uniform(130, 170)),
        source_setpoint=float(rng.uniform(3.0, 3.5)),
        reservoir_start=float(rng.uniform(START_M, STOP_M)),
    )


def flow(margin: float, r: float, k: float, d: float = 0.0) -> float:
    """Intersection of H0 - k(Q/(1-d))² with the system curve; margin = H0 - H_static."""
    return math.sqrt(margin / (r + k / (1 - d) ** 2)) if margin > 0 else 0.0


def wear_curve(t_days: np.ndarray, onset_day: float, ramp_days: float, final: float) -> np.ndarray:
    return final * np.clip((t_days - onset_day) / ramp_days, 0.0, 1.0)


def daily_shape(hour: np.ndarray, knots) -> np.ndarray:
    """Cosine interpolation between the knots: same area as straight lines, no kinks a run detector could mistake for a pump."""
    xs, ys = zip(*knots)
    idx = np.arange(len(xs))
    x = np.interp(hour, xs, idx)
    i = np.minimum(np.floor(x), len(xs) - 2)
    return np.interp(i + (1 - np.cos(np.pi * (x - i))) / 2, idx, ys)


def demand_shape(t_h: np.ndarray) -> np.ndarray:
    weekend = (t_h // 24) % 7 >= 5   # day 1 is a Monday
    return np.where(weekend, daily_shape(t_h % 24, WEEKEND), daily_shape(t_h % 24, WEEKDAY))


def ar1(rng: np.random.Generator, n: int, sd: float, tau_s: float) -> np.ndarray:
    phi = math.exp(-STEP_S / tau_s)
    e = rng.standard_normal(n) * sd * math.sqrt(1 - phi**2)
    e[0] *= 1 / math.sqrt(1 - phi**2)   # starts stationary
    return lfilter([1.0], [1.0, -phi], e)


def draw_demand(streams: dict, days: int) -> tuple[np.ndarray, dict]:
    """Outflow from the reservoir per internal step (demand, bursts, leak) and what went into it."""
    n = days * 86400 // STEP_S
    t_h = np.arange(n) * DT_H
    rng = streams["nuisance"]
    mean = float(rng.uniform(70, 90))
    leak = {"on": bool(rng.random() < 0.3), "rate": float(rng.uniform(5, 10)), "day": float(rng.uniform(15, 60))}
    growth = {"on": bool(rng.random() < 0.3), "day": float(rng.uniform(15, 30))}

    out = mean * demand_shape(t_h) * (1 + ar1(streams["demand"], n, 0.08, 3600))
    if growth["on"]:
        out *= 1 + 0.10 * np.clip((t_h / 24 - growth["day"]) / 30, 0, 1)

    rng = streams["bursts"]
    bursts = []
    for _ in range(rng.poisson(days / 20)):
        start_h = float(rng.uniform(0, days * 24))
        hours, rate = float(rng.uniform(1, 4)), float(rng.uniform(40, 80))
        bursts.append({"start_h": start_h, "hours": hours, "rate": rate})
        out[(t_h >= start_h) & (t_h < start_h + hours)] += rate

    if leak["on"]:
        out[t_h >= leak["day"] * 24] += leak["rate"]
    return out, {"mean": mean, "leak": leak, "growth": growth, "bursts": bursts}


def integrate(p: Plant, base_inflow: float, outflow: np.ndarray, d: np.ndarray, worn: int, swaps: np.ndarray) -> dict:
    """10 s Euler with exact water balance. Control acts on the true reservoir level at the start of each step."""
    n = len(outflow)
    out, wear = outflow.tolist(), d.tolist()
    h_r, h_s = p.reservoir_start, p.source_setpoint
    q_in = base_inflow
    step_rate = INFLOW_RATE * DT_H
    res, src = np.empty(n // SAMPLE_STEPS), np.empty(n // SAMPLE_STEPS)
    runs: list[dict] = []
    pump, starts, run = None, 0, None
    in_r = out_r = in_s = 0.0

    for i in range(n):
        if pump is None and h_r <= START_M:
            swapped = bool(swaps[starts] < SWAP_P)
            pump = (starts % 2) ^ swapped
            starts += 1
            run = {"start_s": i * STEP_S, "pump": pump, "swapped": swapped, "q": 0.0, "out": 0.0, "d": 0.0, "loss": 0.0, "steps": 0}
        elif pump is not None and h_r >= STOP_M:
            runs.append(close_run(run, i))
            pump = None
        if i % SAMPLE_STEPS == 0:
            res[i // SAMPLE_STEPS], src[i // SAMPLE_STEPS] = h_r, h_s

        q = 0.0
        if pump is not None:
            margin = H0 - H_GEO - h_r + h_s
            dk = wear[i] if pump == worn else 0.0
            q = flow(margin, p.r, p.k[pump], dk)
            run["q"] += q
            run["out"] += out[i]
            run["d"] += dk
            run["steps"] += 1
            if dk:
                run["loss"] += 1 - q / flow(margin, p.r, p.k[pump])
        target = min(max(base_inflow + INFLOW_GAIN * (p.source_setpoint - h_s), 0.0), INFLOW_MAX)
        q_in += min(max(target - q_in, -step_rate), step_rate)

        h_r += (q - out[i]) * DT_H / p.area_reservoir
        h_s += (q_in - q) * DT_H / p.area_source
        in_r += q
        out_r += out[i]
        in_s += q_in

    if pump is not None:
        runs.append({**close_run(run, n), "open": True})
    return {
        "reservoir": res,
        "source": src,
        "runs": runs,
        "reservoir_end": h_r,
        "source_end": h_s,
        "balance": balance(p, h_r, h_s, in_r * DT_H, out_r * DT_H, in_s * DT_H),
    }


def close_run(run: dict, i: int) -> dict:
    steps = run["steps"]
    return {
        "start_s": run["start_s"],
        "stop_s": i * STEP_S,
        "pump": run["pump"],
        "swapped": run["swapped"],
        "q_true": run["q"] / steps,
        "outflow_mean": run["out"] / steps,
        "d": run["d"] / steps,
        "flow_loss": run["loss"] / steps,   # at the operating point, smaller than d
        "open": False,
    }


def balance(p: Plant, h_r: float, h_s: float, pumped: float, delivered: float, treated: float) -> float:
    """Largest relative error of either tank: |integrated in - out - volume change| / throughput."""
    dv_r = p.area_reservoir * (h_r - p.reservoir_start)
    dv_s = p.area_source * (h_s - p.source_setpoint)
    return max(abs(pumped - delivered - dv_r) / max(pumped + delivered, 1.0),
               abs(treated - pumped - dv_s) / max(treated + pumped, 1.0))


def void_reason(result: dict) -> str | None:
    if result["source_true"].min() <= 0:
        return "source ran dry"
    if result["source_true"].max() >= SOURCE_HEIGHT_M:
        return "source spilled"
    if result["reservoir_true"].min() <= 0:
        return "reservoir ran dry"
    if result["balance"] >= BALANCE_LIMIT:
        return "water balance"
    return None


def draw_faults(rng: np.random.Generator, days: int, forced: bool = False) -> list[dict]:
    """One fault per 10 days on average, kind drawn evenly. Drift ends with its offset gone; only a step is permanent."""
    faults = []
    for i in range(rng.poisson(days / 10) + int(forced)):
        kind = FAULT_KINDS[int(rng.integers(len(FAULT_KINDS)))]
        is_forced = forced and i == 0
        start = float(rng.uniform(0, 14 if is_forced else days)) * 1440
        sign = float(rng.choice((-1.0, 1.0)))
        minutes = {"spike": 1.0, "stuck": float(rng.uniform(1, 12)) * 60, "drift": float(rng.uniform(1, 3)) * 1440,
                   "step": 0.0, "dropout": float(rng.uniform(1, 24)) * 60}[kind]
        size = {"spike": sign * float(rng.uniform(0.10, 0.50)), "step": sign * float(rng.uniform(0.05, 0.20)),
                "drift": sign * 0.005}.get(kind, 0.0)   # m, or m/h for a drift
        faults.append({"kind": kind, "start_min": int(start), "minutes": int(minutes), "size": size, "forced": is_forced})
    return sorted(faults, key=lambda f: f["start_min"])


def sensor_log(level: np.ndarray, noise: np.ndarray, faults: list[dict]) -> np.ndarray:
    """True level per minute to what the control system logged: faults and noise, then 1 cm steps, then gaps. NaN = missing."""
    t = np.arange(len(level))
    y = level + noise
    for f in faults:
        a, b = f["start_min"], f["start_min"] + f["minutes"]
        if f["kind"] == "spike":
            y[a:a + 1] += f["size"]
        elif f["kind"] == "step":
            y[a:] += f["size"]
        elif f["kind"] == "drift":
            y[a:b] += f["size"] * (t[a:b] - a) / 60
    for f in faults:
        if f["kind"] == "stuck" and f["start_min"] < len(y):
            y[f["start_min"]:f["start_min"] + f["minutes"]] = y[f["start_min"]]
    y = np.round(y * 100) / 100
    for f in faults:
        if f["kind"] == "dropout":
            y[f["start_min"]:f["start_min"] + f["minutes"]] = np.nan
    return y


def draw_sensors(streams: dict, n: int, days: int) -> dict:
    """Noise and faults per sensor. The noise is drawn here, once, so a run and its twin share it."""
    forced = bool(streams["nuisance"].random() < 0.5)
    on_reservoir = bool(streams["nuisance"].random() < 0.5)
    drawn = {}
    for name, stream, gets_forced in (("reservoir", "sensor_reservoir", forced and on_reservoir),
                                      ("source", "sensor_source", forced and not on_reservoir)):
        rng = streams[stream]
        drawn[name] = {"noise": rng.normal(0, NOISE_SD_M, n), "faults": draw_faults(rng, days, gets_forced)}
    return {"forced_fault": forced, **drawn}


def levels_hash(reservoir: np.ndarray, source: np.ndarray) -> str:
    return hashlib.sha256(reservoir.tobytes() + source.tobytes()).hexdigest()


def draw_streams(seed: int, condition: int, attempt: int) -> dict:
    """Condition, then attempt, then one stream per kind of draw: fixed order, so one scenario reproduces on its own."""
    per_condition = np.random.SeedSequence(seed).spawn(len(CONDITIONS))[condition]
    children = per_condition.spawn(MAX_ATTEMPTS)[attempt].spawn(len(STREAMS))
    return {name: np.random.default_rng(s) for name, s in zip(STREAMS, children)}


def simulate(seed: int, condition: int, days: int = DAYS) -> tuple[dict, dict]:
    """The degraded run and its healthy twin, as (degraded, twin). Either one void redraws both, and the void is logged."""
    final, ramp = CONDITIONS[condition]
    voids = []
    for attempt in range(MAX_ATTEMPTS):
        streams = draw_streams(seed, condition, attempt)
        p = draw_plant(streams["plant"])
        outflow, demand = draw_demand(streams, days)
        rng = streams["wear"]
        worn, onset = int(rng.integers(2)), float(rng.uniform(22, 35))
        swaps = streams["swaps"].random(MAX_STARTS)
        sensors = draw_sensors(streams, days * 1440, days)
        t_days = np.arange(len(outflow)) * DT_H / 24

        pair = []
        for d_final in (final, 0.0):
            r = integrate(p, demand["mean"], outflow, wear_curve(t_days, onset, ramp, d_final), worn, swaps)
            r["reservoir_true"], r["source_true"] = r.pop("reservoir"), r.pop("source")
            r["reservoir"] = sensor_log(r["reservoir_true"], sensors["reservoir"]["noise"], sensors["reservoir"]["faults"])
            r["source"] = sensor_log(r["source_true"], sensors["source"]["noise"], sensors["source"]["faults"])
            r.update(plant=p, demand=demand, wear={"pump": worn, "onset_day": onset, "final": d_final, "ramp_days": ramp},
                     forced_fault=sensors["forced_fault"], faults={k: sensors[k]["faults"] for k in ("reservoir", "source")},
                     levels_sha256=levels_hash(r["reservoir"], r["source"]))
            pair.append(r)
        reasons = [(tag, void_reason(r)) for tag, r in zip(("degraded", "twin"), pair)]
        bad = [f"{tag}: {why}" for tag, why in reasons if why]
        if not bad:
            for r in pair:
                r["voids"] = voids
            return pair[0], pair[1]
        voids.append({"attempt": attempt, "reasons": bad})
    raise RuntimeError(f"seed {seed} condition {condition}: void {MAX_ATTEMPTS} times")


def truth_log(seed: int, condition: int, r: dict) -> dict:
    final, ramp = CONDITIONS[condition]
    bursts = [(b["start_h"] * 3600, (b["start_h"] + b["hours"]) * 3600) for b in r["demand"]["bursts"]]
    runs = [{**run, "burst": any(a < run["stop_s"] and run["start_s"] < b for a, b in bursts), "both_pumps": False}
            for run in r["runs"]]
    return {
        "seed": seed, "condition": {"d": final, "ramp_days": ramp}, "plant": asdict(r["plant"]), "wear": r["wear"],
        "demand": r["demand"], "forced_fault": r["forced_fault"], "faults": r["faults"], "runs": runs, "voids": r["voids"],
        "balance": r["balance"], "levels_sha256": r["levels_sha256"],
        "levels": {"reservoir": [float(r["reservoir_true"].min()), float(r["reservoir_true"].max())],
                   "source": [float(r["source_true"].min()), float(r["source_true"].max())]},
    }


def write_scenario(folder: Path, truth: dict, r: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(folder / "levels.npz", reservoir_m=r["reservoir"], source_m=r["source"],
                        area_reservoir_m2=r["plant"].area_reservoir, area_source_m2=r["plant"].area_source)
    (folder / "truth.json").write_text(json.dumps(truth, indent=1) + "\n")


def summary_row(truth: dict) -> dict:
    runs, w = truth["runs"], truth["wear"]
    worn = [r for r in runs if r["pump"] == w["pump"]]
    hours = [(r["stop_s"] - r["start_s"]) / 3600 for r in runs]
    return {
        "runs": len(runs), "voids": len(truth["voids"]), "run_hours_median": float(np.median(hours)), "run_hours_max": max(hours),
        "swap_share": sum(r["swapped"] for r in runs) / len(runs), "source_range_m": truth["levels"]["source"],
        "reservoir_range_m": truth["levels"]["reservoir"], "balance": truth["balance"], "d_end": worn[-1]["d"],
        "flow_loss_end": worn[-1]["flow_loss"], "q_true_median": float(np.median([r["q_true"] for r in runs])),
        "faults": sum(len(f) for f in truth["faults"].values()), "forced_fault": truth["forced_fault"],
        "leak": truth["demand"]["leak"]["on"], "growth": truth["demand"]["growth"]["on"], "bursts": len(truth["demand"]["bursts"]),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--days", type=int, default=DAYS)
    a = ap.parse_args()
    started = time.monotonic()
    rows = {}
    for condition, (final, ramp) in enumerate(CONDITIONS):
        name = f"d{final * 100:02.0f}-r{ramp:02d}"
        for tag, r in zip(("degraded", "twin"), simulate(a.seed, condition, a.days)):
            truth = truth_log(a.seed, condition, r)
            write_scenario(a.out / name / tag, truth, r)
            rows[f"{name}/{tag}"] = summary_row(truth)
    summary = {"seed": a.seed, "days": a.days, "seconds": time.monotonic() - started, "scenarios": rows}
    (a.out / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    print(f"seed {a.seed}: {len(rows)} scenarios in {summary['seconds']:.0f} s")


if __name__ == "__main__":
    main()
