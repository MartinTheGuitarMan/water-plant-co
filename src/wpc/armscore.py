"""Arm scores against truth (docs/success-criteria.md, section 3): M4 detection and delay, M5 false alarms, M6 reference poisoning.

    python -m wpc.armscore --sim runs/dev-sim-1 --seed 1 --out runs/dev-arms-1
    python -m wpc.armscore --pool runs/night/dev-arms-*

Arms (b), (b-unchecked), (c) and, for study 1b, (b-light), over a small grid of alarm parameters: dev seeds only, to choose the values the freeze amendment fixes.
Levels go through wpc.frontend, wpc.attribute and wpc.reference; truth stays here.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from wpc import adaptive, attribute, frontend, reference, score

DAYS = 63
THRESHOLDS = (0.03, 0.04, 0.05, 0.06)
PERSISTS = (3, 5, 9)
ARMS = {"b": True, "b_unchecked": False, "c": True, "b_light": "light"}   # reference check per arm; b_light is study 1b
A_THRESHOLDS = (0.05, 0.10, 0.15, 0.25, 0.40)   # arm (a): fill time over its baseline
A_ALPHAS = (0.03, 0.10)
ALARMS = {"b": reference.alarms, "b_unchecked": reference.alarms, "c": reference.relative_alarms, "b_light": reference.alarms}


def label_map(truth: dict, runs: list[dict], labels: list[int]) -> dict:
    """Label -> true pump, the better of the two mappings over the matched runs (labels are arbitrary)."""
    lab = {id(d): x for d, x in zip(runs, labels)}
    pairs = score.match_runs(runs, [t for t in truth["runs"] if not t["open"]])
    flip = sum(lab[id(d)] == t["pump"] for d, t in pairs) < len(pairs) / 2
    return {0: int(flip), 1: int(not flip)}


def judge(truth: dict, ref: dict, episodes: list[dict], pumps: dict, degraded: bool) -> dict:
    """One scenario, one arm setting: pump-months scored, false episodes, and for a degraded run detection and delay."""
    worn, onset = truth["wear"]["pump"], truth["wear"]["onset_day"]
    months = sum((DAYS - f["end_day"]) / 30 for f in ref.values() if f is not None)
    false, after = 0, []
    for e in episodes:
        pump, day = pumps[e["label"]], e["start_min"] / 1440
        if degraded and day >= onset:
            after.append((day, pump))
        if not degraded or pump != worn or day < onset:
            false += 1
    row = {"months": months, "false": false, "no_reference": sum(f is None for f in ref.values())}
    if degraded:
        hits = [day for day, pump in after if pump == worn]
        row.update(detected=bool(hits), delay=min(hits) - onset if hits else None,
                   first_right=after[0][1] == worn if after else None,
                   worn_has_reference=any(f is not None and pumps[lab] == worn for lab, f in ref.items()))
    return row


def judge_plant(truth: dict, episodes: list[dict], degraded: bool, first_day: int = adaptive.START_DAY) -> dict:
    """Arm (a): plant-level alarms, scored over both pumps from day `first_day`. Any alarm after onset detects; any other is false."""
    onset = truth["wear"]["onset_day"]
    days = [e["start_min"] / 1440 for e in episodes]
    row = {"months": 2 * (DAYS - first_day) / 30, "false": sum(not degraded or d < onset for d in days), "no_reference": 0}
    if degraded:
        hits = [d for d in days if d >= onset]
        row.update(detected=bool(hits), delay=min(hits) - onset if hits else None, first_right=None, worn_has_reference=True)
    return row


def score_pair(folder: Path) -> dict:
    """Both runs of one condition: degraded and twin, every arm and grid point."""
    out = {}
    for kind in ("degraded", "twin"):
        z = np.load(folder / kind / "levels.npz")
        truth = json.loads((folder / kind / "truth.json").read_text())
        runs = frontend.analyse(z["reservoir_m"], z["source_m"], float(z["area_reservoir_m2"]), float(z["area_source_m2"]))
        labels = attribute.attribute(runs)
        pumps = label_map(truth, runs, labels)
        rows = {}
        for arm, checked in ARMS.items():
            ref = reference.build(runs, labels, checked)
            series = reference.deficits(runs, labels, ref)
            rows[arm] = {"reference": {str(pumps[lab]): f for lab, f in ref.items()}}
            for th in THRESHOLDS:
                for n in PERSISTS:
                    rows[arm][f"{th}/{n}"] = judge(truth, ref, ALARMS[arm](series, th, n), pumps, kind == "degraded")
        rows["a"] = {"reference": {}}
        for alpha in A_ALPHAS:
            series = adaptive.fill_series(runs, alpha)
            for th in A_THRESHOLDS:
                for n in PERSISTS:
                    rows["a"][f"{th}/{n}/{alpha}"] = judge_plant(truth, adaptive.alarms(series, th, n), kind == "degraded")
        out[kind] = {"d": truth["condition"]["d"], "ramp": truth["condition"]["ramp_days"], "forced_fault": truth["forced_fault"],
                     "leak": truth["demand"]["leak"]["on"], "growth": truth["demand"]["growth"]["on"], "arms": rows}
    return out


def wilson(k: int, n: int, z: float = 1.96) -> list[float] | None:
    if n == 0:
        return None
    p = k / n
    centre, half = (p + z * z / (2 * n)) / (1 + z * z / n), z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return [round(centre - half, 3), round(centre + half, 3)]


def pool(pairs: list[dict]) -> dict:
    """Per arm and grid point: detection and median delay per condition, false alarms per pump-month, right pump, M6."""
    out: dict = {}
    for arm in (*ARMS, "a"):
        for key in pairs[0]["degraded"]["arms"][arm]:
            if key == "reference":
                continue
            rows = [(p[kind], p[kind]["arms"][arm][key]) for p in pairs for kind in ("degraded", "twin")]
            months = sum(r["months"] for _, r in rows)
            false = sum(r["false"] for _, r in rows)
            per: dict = {}
            for s, r in rows:
                if "detected" not in r:
                    continue
                c = per.setdefault(f"d{s['d']:.2f}-r{s['ramp']:02d}", {"n": 0, "k": 0, "delays": []})
                c["n"] += 1
                c["k"] += r["detected"]
                if r["detected"]:
                    c["delays"].append(r["delay"])
            firsts = [r["first_right"] for _, r in rows if r.get("first_right") is not None]
            poisoned = sum((not r["detected"] if "detected" in r else 0) + r["false"] for s, r in rows if s["forced_fault"])
            out.setdefault(arm, {})[key] = {
                "false_per_pump_month": false / months if months else None, "false": false, "pump_months": round(months, 1),
                "detection": {c: {"rate": v["k"] / v["n"], "n": v["n"], "wilson": wilson(v["k"], v["n"]),
                                  "median_delay": float(np.median(v["delays"])) if v["delays"] else None} for c, v in sorted(per.items())},
                "right_pump": sum(firsts) / len(firsts) if firsts else None,
                "m6": poisoned,
                "false_with_leak_or_growth": sum(r["false"] for s, r in rows if s["leak"] or s["growth"]),
            }
    refs = [p[kind]["arms"]["b"]["reference"] for p in pairs for kind in ("degraded", "twin")]
    out["pumps_with_reference_b"] = float(np.mean([f is not None for r in refs for f in r.values()]))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sim", type=Path)
    ap.add_argument("--seed", type=int)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--pool", type=Path, nargs="*")
    a = ap.parse_args()
    if a.pool:
        pairs = [p for path in a.pool for p in json.loads((path / "arms.json").read_text())["pairs"].values()]
        json.dump(pool(pairs), sys.stdout, indent=1)
        return
    started = time.monotonic()
    pairs = {folder.name: score_pair(folder) for folder in sorted(p for p in a.sim.iterdir() if (p / "degraded").is_dir())}
    out = {"seed": a.seed, "sim": a.sim.name, "seconds": time.monotonic() - started, "pairs": pairs}
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "arms.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"seed {a.seed}: {out['seconds']:.0f} s")


if __name__ == "__main__":
    main()
