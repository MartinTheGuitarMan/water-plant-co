"""Front-end scores against truth (docs/success-criteria.md, section 3): M1 run detection, M2 flow estimate and M3 attribution.

    python -m wpc.score --sim runs/dev-sim-1 --seed 1 --out runs/dev-fe-1
    python -m wpc.score --pool runs/night/dev-fe-*

Reads each scenario's levels.npz and truth.json from --sim; levels go through wpc.frontend, truth stays here. Dev seeds only: the
verdict step has its own run.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from wpc import attribute, frontend

TOLERANCE_S = 300       # M1: start and stop each within ±5 min
FROM_DAY = 14           # earliest end of a reference window; arms score from the real end of theirs
FIT_WINDOWS = (30, 45, 60)
REFERENCE_DAYS = (14, 21)   # section 2, arm (b): the window and its furthest extension
REFERENCE_RUNS = 8
SMALL_GAP = 0.02        # H3: pumps closer than this
ESTIMATORS = ("q_whole", "q_reservoir", "q_source", "q_kink")


def match_runs(detected: list[dict], truth: list[dict]) -> list[tuple[dict, dict]]:
    pairs = []
    for t in truth:
        for d in detected:
            if abs(d["start_min"] * 60 - t["start_s"]) <= TOLERANCE_S and abs(d["stop_min"] * 60 - t["stop_s"]) <= TOLERANCE_S:
                pairs.append((d, t))
                break
    return pairs


def fault_stretches(truth: dict) -> list[tuple[int, int]]:
    """Fault minutes on either sensor, with the check margin around them."""
    m = frontend.CHECK_MARGIN
    return [(f["start_min"] - m, f["start_min"] + f["minutes"] + m) for sensor in truth["faults"].values() for f in sensor]


def clear_of_faults(t: dict, stretches: list[tuple[int, int]]) -> bool:
    return not any(a * 60 < t["stop_s"] and t["start_s"] < b * 60 for a, b in stretches)


def reference_counts(truth: dict, runs: list[dict], ignore: tuple[str, ...] = ()) -> dict:
    """Accepted runs per true pump in the reference window. True pumps, so an upper bound until attribution exists."""
    counts = {str(day): [0, 0] for day in REFERENCE_DAYS}
    for d, t in match_runs(runs, truth["runs"]):
        if set(d["checks"]) - set(ignore):
            continue
        for day in REFERENCE_DAYS:
            counts[str(day)][t["pump"]] += t["stop_s"] <= day * 86400
    return counts


def score_scenario(truth: dict, runs: list[dict]) -> dict:
    t0 = FROM_DAY * 86400
    true_runs = [t for t in truth["runs"] if t["start_s"] >= t0 and not t["open"]]
    found = [d for d in runs if d["start_min"] * 60 >= t0]
    pairs = match_runs(found, true_runs)
    stretches = fault_stretches(truth)
    calm = [t for t in true_runs if clear_of_faults(t, stretches)]
    calm_found = len(match_runs(found, calm))
    row = {
        "true": len(true_runs), "detected": len(found), "matched": len(pairs), "calm_true": len(calm), "calm_matched": calm_found,
        "accepted": sum(not d["checks"] for d in found),
        "failed": {},
        "errors": {name: [] for name in ESTIMATORS},
        "burst_errors": [],
        "demand_gaps": [],
        "reference": reference_counts(truth, runs),
        "reference_no_demand_check": reference_counts(truth, runs, ("demand",)),
    }
    for d in found:
        for c in d["checks"]:
            row["failed"][c] = row["failed"].get(c, 0) + 1
    for d, t in pairs:
        if d["checks"]:
            continue
        for name in ESTIMATORS:
            row["errors"][name].append(float(d[name] / t["q_true"] - 1))
        if t["burst"]:
            row["burst_errors"].append(float(d["q_kink"] / t["q_true"] - 1))
        row["demand_gaps"].append(float(((d["demand_before"] + d["demand_after"]) / 2 - t["outflow_mean"]) / t["q_true"]))
    return row


def attribution_row(truth: dict, runs: list[dict]) -> dict:
    """M3 on the detected runs that match a true run. Labels are arbitrary, so the scenario's better mapping counts."""
    labels = {id(d): label for d, label in zip(runs, attribute.attribute(runs))}
    pairs = match_runs(runs, [t for t in truth["runs"] if not t["open"]])
    agree = [labels[id(d)] == t["pump"] for d, t in pairs]
    flip = sum(agree) < len(agree) / 2
    q0, q1 = truth["plant"]["q_design"]
    seen_true, seen = {id(t) for _, t in pairs}, {id(d) for d, _ in pairs}
    row = {"lost_days": [round(t["start_s"] / 86400, 2) for t in truth["runs"] if id(t) not in seen_true and not t["open"]],
           "extra_days": [round(d["start_min"] / 1440, 2) for d in runs if id(d) not in seen],
           "rise_days": [round(d["start_min"] / 1440, 2) for d in runs if d["idle_rise"] >= attribute.MISSED_RISE_M],
           "largest_rise": max((d["idle_rise"] for d in runs), default=0.0),
           "gap": abs(q1 / q0 - 1), "n": 0, "right": 0, "early_n": 0, "early_right": 0,
           "wrong_swapped": 0, "wrong_worn": 0, "wrong_other": 0, "swapped": 0, "swapped_found": 0}
    for (d, t), same in zip(pairs, agree):
        right = same != flip
        if t["stop_s"] <= FROM_DAY * 86400:
            row["early_n"] += 1
            row["early_right"] += right
            continue
        row["n"] += 1
        row["right"] += right
        row["swapped"] += t["swapped"]
        row["swapped_found"] += t["swapped"] and right
        if not right:
            row["wrong_swapped" if t["swapped"] else "wrong_worn" if t["d"] > 0 else "wrong_other"] += 1
    return row


def pool_m3(rows: list[dict]) -> dict:
    total = {k: sum(r[k] for r in rows) for k in rows[0] if isinstance(rows[0][k], int)}
    small = [r for r in rows if r["gap"] < SMALL_GAP]
    large = [r for r in rows if r["gap"] >= SMALL_GAP]

    def share(part: list[dict]) -> float | None:
        return sum(r["right"] for r in part) / max(sum(r["n"] for r in part), 1) if part else None

    return {**total, "m3": total["right"] / max(total["n"], 1), "m3_early": total["early_right"] / max(total["early_n"], 1),
            "m3_small_gap": share(small), "m3_large_gap": share(large), "scenarios_small_gap": len(small),
            "worst_scenario": min(r["right"] / max(r["n"], 1) for r in rows)}


def pool_rows(rows: list[dict]) -> dict:
    """Totals over scenarios; M2 is the median of the absolute relative error, with its 90th percentile and the mean bias."""
    total = {k: sum(r[k] for r in rows) for k in ("true", "detected", "matched", "calm_true", "calm_matched", "accepted")}
    failed: dict = {}
    for r in rows:
        for k, v in r["failed"].items():
            failed[k] = failed.get(k, 0) + v
    m2 = {}
    for name in ESTIMATORS:
        e = np.array([x for r in rows for x in r["errors"][name]])
        e = e[~np.isnan(e)]
        m2[name] = {"n": len(e), "median_abs": float(np.median(np.abs(e))), "p90_abs": float(np.percentile(np.abs(e), 90)),
                    "bias": float(e.mean())} if len(e) else {"n": 0}
    burst = np.abs(np.array([x for r in rows for x in r["burst_errors"]]))
    gaps = [x for r in rows for x in r["demand_gaps"]]

    def reached(key: str, day: int) -> float:
        return float(np.mean([n >= REFERENCE_RUNS for r in rows for n in r[key][str(day)]]))

    m3 = [r["m3"] for r in rows if "m3" in r]
    return {
        **total, "failed": failed,
        "attribution": pool_m3(m3) if m3 else None,
        "m1_precision": total["matched"] / max(total["detected"], 1), "m1_recall": total["matched"] / max(total["true"], 1),
        "m1_recall_calm": total["calm_matched"] / max(total["calm_true"], 1),
        "accepted_share": total["accepted"] / max(total["detected"], 1),
        "m2": m2, "m2_burst_kink": float(np.median(burst)) if len(burst) else None,
        "demand_gap_mean": float(np.mean(gaps)) if gaps else None,   # interpolated minus true demand, as a share of the flow
        "pumps_with_reference": {day: reached("reference", day) for day in REFERENCE_DAYS},
        "pumps_with_reference_no_demand_check": {day: reached("reference_no_demand_check", day) for day in REFERENCE_DAYS},
    }


def score_sim(sim: Path, fit_window: int) -> dict:
    rows = {}
    for folder in sorted(p.parent for p in sim.glob("*/*/levels.npz")):
        z = np.load(folder / "levels.npz")
        truth = json.loads((folder / "truth.json").read_text())
        runs = frontend.analyse(z["reservoir_m"], z["source_m"], float(z["area_reservoir_m2"]), float(z["area_source_m2"]), fit_window)
        rows[f"{folder.parent.name}/{folder.name}"] = {**score_scenario(truth, runs), "m3": attribution_row(truth, runs)}
    return rows


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", type=Path)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--pool", type=Path, nargs="*")
    a = ap.parse_args()
    if a.pool:
        rows: dict = {}
        for path in a.pool:
            for window, scenarios in json.loads((path / "frontend.json").read_text())["rows"].items():
                rows.setdefault(window, []).extend(scenarios.values())
        json.dump({w: pool_rows(r) for w, r in rows.items()}, sys.stdout, indent=1)
        return
    started = time.monotonic()
    rows = {str(w): score_sim(a.sim, w) for w in FIT_WINDOWS}
    pooled = {w: pool_rows(list(r.values())) for w, r in rows.items()}
    out = {"seed": a.seed, "sim": a.sim.name, "seconds": time.monotonic() - started, "rows": rows, "pooled": pooled}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "frontend.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"seed {a.seed}: {out['seconds']:.0f} s")


if __name__ == "__main__":
    main()
