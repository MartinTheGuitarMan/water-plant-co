"""The verdict (docs/success-criteria.md, sections 4 and 5), applied to the frozen settings of the 2026-11-06 amendment.

    python -m wpc.verdict --arms runs/night/lock-arms-* --fe runs/night/lock-fe-* --out reports/verdict-study1.md

Reads armscore's arms.json and score's frontend.json. Pass rules use point estimates; nothing here is tuned.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from wpc import armscore, frontend, score

FROZEN = {"b": "0.05/5", "b_unchecked": "0.05/5", "c": "0.05/5", "a": "0.25/9/0.1"}
PRIMARY = "b"


def cells(pairs: list[dict], arm: str) -> list[tuple[dict, dict]]:
    return [(p[k], p[k]["arms"][arm][FROZEN[arm]]) for p in pairs for k in ("degraded", "twin")]


def detection(rows, d: float, ramps: tuple[int, ...] = (3, 14)) -> dict:
    sel = [r for s, r in rows if "detected" in r and abs(s["d"] - d) < 1e-9 and s["ramp"] in ramps]
    k = sum(r["detected"] for r in sel)
    delays = [r["delay"] for r in sel if r["detected"]]
    return {"n": len(sel), "k": k, "rate": k / len(sel) if sel else None, "wilson": armscore.wilson(k, len(sel)),
            "median_delay": float(np.median(delays)) if delays else None}


def arm_summary(pairs: list[dict], arm: str) -> dict:
    rows = cells(pairs, arm)
    months = sum(r["months"] for _, r in rows)
    firsts = [r["first_right"] for _, r in rows if r.get("first_right") is not None]
    return {"false_per_pump_month": sum(r["false"] for _, r in rows) / months, "pump_months": round(months, 1),
            "d20": detection(rows, 0.20), "d10": detection(rows, 0.10), "d05": detection(rows, 0.05),
            "d10_slow": detection(rows, 0.10, (14,)), "d20_slow": detection(rows, 0.20, (14,)),
            "right_pump": sum(firsts) / len(firsts) if firsts else None,
            "m6": sum((not r["detected"] if "detected" in r else 0) + r["false"] for s, r in rows if s["forced_fault"]),
            "scenarios_forced_fault": sum(1 for s, _ in rows if s["forced_fault"])}


def slow_ge10(pairs: list[dict], arm: str) -> float:
    rows = [r for s, r in cells(pairs, arm) if "detected" in r and s["ramp"] == 14 and s["d"] >= 0.10 - 1e-9]
    return sum(r["detected"] for r in rows) / len(rows)


def decide(pairs: list[dict]) -> dict:
    s = {arm: arm_summary(pairs, arm) for arm in FROZEN}
    p = s[PRIMARY]
    c1 = {"d20_detection": p["d20"]["rate"] >= 0.90, "d20_delay": p["d20"]["median_delay"] is not None and p["d20"]["median_delay"] <= 7,
          "d10_detection": p["d10"]["rate"] >= 0.70, "d10_delay": p["d10"]["median_delay"] is not None and p["d10"]["median_delay"] <= 14,
          "false_alarms": p["false_per_pump_month"] <= 0.5, "right_pump": p["right_pump"] is not None and p["right_pump"] >= 0.90}
    gap = slow_ge10(pairs, PRIMARY) - slow_ge10(pairs, "a")
    m6b, m6u = s["b"]["m6"], s["b_unchecked"]["m6"]
    c3 = "not tested" if m6b == 0 and m6u == 0 else ("pass" if m6b <= m6u / 2 else "fail")
    if all(c1.values()):
        word = "Yes: tank levels alone detect pump wear"
    elif all((v["d20"]["rate"] or 0) < 0.5 for v in s.values()):
        word = "No"
    else:
        word = "Not shown"
    return {"word": word, "c1": c1, "c1_pass": all(c1.values()), "c2_gap": gap, "c2_pass": gap >= 0.20, "c3": c3, "arms": s}


def front_end(path_list: list[Path]) -> dict:
    rows = []
    for path in path_list:
        rows.extend(json.loads((path / "frontend.json").read_text())["rows"][str(frontend.FIT_WINDOW)].values())
    return score.pool_rows(rows)


def pct(x) -> str:
    return "-" if x is None else f"{100 * x:.0f} %"


def report(v: dict, fe: dict, n_seeds: int) -> str:
    L = [f"# Study 1 verdict: virtual pump sensors from tank levels", "",
         f"TLDR: **{v['word']}**, because the pre-registered pass rule, applied once to the {n_seeds} locked seeds with the frozen settings, "
         f"{'passes' if v['c1_pass'] else 'fails'} C1; the numbers are below.", "",
         "Locked seeds 101-115, run once, frozen settings of the 2026-11-06 amendment, primary arm (b) with the 30 % demand check as written. "
         "Simulated, fictional plant; no real data.", "", "## C1 (primary arm b)", "",
         "| Part | Result | Bar | Met |", "|---|---|---|---|"]
    p = v["arms"][PRIMARY]
    d = lambda x: "-" if x["median_delay"] is None else f"{x['median_delay']:.1f} d"
    for lab, key, bar_d, bar_t in (("D = 20 %", "d20", "90 %", "7 d"), ("D = 10 %", "d10", "70 %", "14 d")):
        L.append(f"| {lab} detection | {pct(p[key]['rate'])} ({p[key]['k']}/{p[key]['n']}, Wilson {p[key]['wilson'][0]:.2f}-{p[key]['wilson'][1]:.2f}) | >= {bar_d} | {v['c1'][key + '_detection']} |")
        L.append(f"| {lab} median delay | {d(p[key])} | <= {bar_t} | {v['c1'][key + '_delay']} |")
    L += [f"| False alarms per pump-month | {p['false_per_pump_month']:.2f} over {p['pump_months']} pump-months | <= 0.5 | {v['c1']['false_alarms']} |",
          f"| Right pump | {pct(p['right_pump'])} | >= 90 % | {v['c1']['right_pump']} |", "",
          f"D = 5 % probe (no pass rule): {pct(p['d05']['rate'])} ({p['d05']['k']}/{p['d05']['n']}).", "", "## Arms side by side (frozen settings)", "",
          "| Arm | D 20 % | D 10 % | D 5 % | false / pump-month | M6 |", "|---|---|---|---|---|---|"]
    for arm, s in v["arms"].items():
        L.append(f"| {arm} | {pct(s['d20']['rate'])} | {pct(s['d10']['rate'])} | {pct(s['d05']['rate'])} | {s['false_per_pump_month']:.2f} | {s['m6']} |")
    L += ["", f"## C2 frozen beats adaptive: slow ramps, D >= 10 %", "",
          f"Gap (b minus a) {100 * v['c2_gap']:.0f} points; bar 20. {'Pass' if v['c2_pass'] else 'Fail'}.", "",
          f"## C3 the check earns its place", "", f"M6 arm (b) {v['arms']['b']['m6']} against (b-unchecked) {v['arms']['b_unchecked']['m6']}: {v['c3']}.", "",
          "## C4 front end (soft)", "",
          f"M1 precision {pct(fe['m1_precision'])}, recall {pct(fe['m1_recall'])}; M2 median error {100 * fe['m2']['q_kink']['median_abs']:.1f} %; "
          f"M3 {pct(fe['attribution']['m3'])}. Targets: 98 %, 98 %, 3 %, 95 %.", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", type=Path, nargs="+", required=True)
    ap.add_argument("--fe", type=Path, nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    pairs = [p for path in a.arms for p in json.loads((path / "arms.json").read_text())["pairs"].values()]
    v = decide(pairs)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(report(v, front_end(a.fe), len(a.arms)) + "\n")
    print(v["word"])


if __name__ == "__main__":
    main()
