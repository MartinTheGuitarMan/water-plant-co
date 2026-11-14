"""The verdict (docs/success-criteria.md, sections 4 and 5), applied to the frozen settings of the 2026-11-06 amendment.

    python -m wpc.verdict --arms runs/night/lock-arms-* --fe runs/night/lock-fe-* --out reports/verdict-study1.md
    python -m wpc.verdict --study 1b --arms runs/night/lock1b-arms-* --fe runs/night/lock1b-fe-* --out reports/verdict-study1b.md

Reads armscore's arms.json and score's frontend.json. Pass rules use point estimates; nothing here is tuned.
Study 1b (docs/success-criteria-1b.md, section 5): C1b, C5, C6, the kill rule and M7, from arms b_light, b and b_unchecked.
"""
import argparse
import json
from pathlib import Path

import numpy as np

from wpc import armscore, frontend, score

FROZEN = {"b": "0.05/5", "b_unchecked": "0.05/5", "c": "0.05/5", "a": "0.25/9/0.1"}
PRIMARY = "b"
FROZEN_1B = {"b_light": "0.05/5", "b": "0.05/5", "b_unchecked": "0.05/5"}   # same settings as study 1; nothing tuned for 1b
PRIMARY_1B = "b_light"
SETTING = {**FROZEN, **FROZEN_1B}


def cells(pairs: list[dict], arm: str) -> list[tuple[dict, dict]]:
    return [(p[k], p[k]["arms"][arm][SETTING[arm]]) for p in pairs for k in ("degraded", "twin")]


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


def pumps_with_reference(pairs: list[dict], arm: str) -> float:
    """M7: the share of pumps (both pumps of every scenario, degraded and twin) with a reference by day 21."""
    refs = [f for p in pairs for k in ("degraded", "twin") for f in p[k]["arms"][arm]["reference"].values()]
    return float(np.mean([f is not None for f in refs]))


def decide_1b(pairs: list[dict]) -> dict:
    """Study 1b: C1b, C5, C6, the kill rule and the verdict word, exactly as docs/success-criteria-1b.md, section 5, writes them."""
    s = {arm: arm_summary(pairs, arm) for arm in FROZEN_1B}
    m7 = {arm: pumps_with_reference(pairs, arm) for arm in FROZEN_1B}
    p, b, u = s[PRIMARY_1B], s["b"], s["b_unchecked"]
    d20, d10 = p["d20"]["rate"], p["d10"]["rate"]
    c1 = {"d20_detection": d20 >= 0.90, "d20_delay": p["d20"]["median_delay"] is not None and p["d20"]["median_delay"] <= 7,
          "d10_detection": d10 >= 0.70, "d10_delay": p["d10"]["median_delay"] is not None and p["d10"]["median_delay"] <= 14,
          "false_alarms": p["false_per_pump_month"] <= 0.5, "right_pump": p["right_pump"] is not None and p["right_pump"] >= 0.90}
    # Section 5.2. Differences are in percentage points, rounded so that exactly 10 or 20 points is not lost to float noise.
    gain = round(100 * (d20 - b["d20"]["rate"]), 6)
    meets_bars = c1["d20_detection"] and c1["d10_detection"]
    falsified_1 = not c1["d20_detection"] and u["d20"]["rate"] >= 0.90
    falsified_2 = abs(gain) <= 10
    if meets_bars and gain >= 20:
        c5 = "supported"
    elif falsified_1 or falsified_2:
        c5 = "falsified"
    else:
        c5 = "inconclusive"
    m6l, m6u = p["m6"], u["m6"]
    c6 = "not tested" if m6l == 0 and m6u == 0 else ("pass" if m6l <= m6u / 2 else "fail")
    # Section 5.5: the kill rule.
    killed = []
    if p["false_per_pump_month"] > 0.5 or (p["right_pump"] is not None and p["right_pump"] < 0.90):
        killed.append("check was needed")
    if d20 < 0.50:
        killed.append("light check failed")
    if all(c1.values()):
        word = "Yes with a light check: tank levels alone detect pump wear when the reference check screens sensor faults only"
    elif all(v["d20"]["rate"] < 0.5 for v in s.values()):
        word = "No"
    else:
        word = "Not shown"
    failed = [k for k, v in c1.items() if not v]
    return {"word": word, "c1": c1, "c1_pass": all(c1.values()), "failed_parts": failed, "c5": c5, "c5_gain_points": gain,
            "c5_falsified_by": [n for n, on in ((1, falsified_1), (2, falsified_2)) if on], "c6": c6, "killed": killed, "m7": m7, "arms": s}


def report_1b(v: dict, fe: dict, n_seeds: int, smoke: bool = False) -> str:
    p, d = v["arms"][PRIMARY_1B], (lambda x: "-" if x["median_delay"] is None else f"{x['median_delay']:.1f} d")
    kill = "; ".join(v["killed"]) if v["killed"] else "not triggered"
    if smoke:
        head = ["# Study 1b SMOKE on dev seeds: not a verdict", "",
                f"TLDR: **smoke only, not a verdict**: the pipeline and the verdict code ran on {n_seeds} dev seeds; the line the rule would print is \"{v['word']}\". "
                "Dev seeds prove nothing for the study; the locked seeds 201-230 have not been run.", "",
                "Dev seeds 21-25, settings frozen as in the 2026-11-06 amendment. Simulated, fictional plant; no real data.", ""]
    else:
        head = ["# Study 1b verdict: does a lighter reference check fix the starved reference?", "",
                f"TLDR: **{v['word']}**, because the pre-registered pass rule of study 1b, applied once to the {n_seeds} locked seeds with the frozen settings, "
                f"{'passes' if v['c1_pass'] else 'fails (' + ', '.join(v['failed_parts']) + ')'} C1b; study 1's verdict (not shown) is unchanged.", "",
                "Locked seeds 201-230, run once, settings frozen as in the 2026-11-06 amendment, primary arm b-light (light reference check). "
                "Simulated, fictional plant; no real data.", ""]
    L = [*head, "## C1b (primary arm b-light)", "", "| Part | Result | Bar | Met |", "|---|---|---|---|"]
    for lab, key, bar_d, bar_t in (("D = 20 %", "d20", "90 %", "7 d"), ("D = 10 %", "d10", "70 %", "14 d")):
        L.append(f"| {lab} detection | {pct(p[key]['rate'])} ({p[key]['k']}/{p[key]['n']}, Wilson {p[key]['wilson'][0]:.2f}-{p[key]['wilson'][1]:.2f}) | >= {bar_d} | {v['c1'][key + '_detection']} |")
        L.append(f"| {lab} median delay | {d(p[key])} | <= {bar_t} | {v['c1'][key + '_delay']} |")
    L += [f"| False alarms per pump-month | {p['false_per_pump_month']:.2f} over {p['pump_months']} pump-months | <= 0.5 | {v['c1']['false_alarms']} |",
          f"| Right pump | {pct(p['right_pump'])} | >= 90 % | {v['c1']['right_pump']} |", "",
          f"D = 5 % probe (no pass rule): {pct(p['d05']['rate'])} ({p['d05']['k']}/{p['d05']['n']}).", "",
          "## Arms side by side (frozen settings)", "",
          "| Arm | D 20 % | D 10 % | D 5 % | false / pump-month | right pump | M6 | M7 pumps with a reference |", "|---|---|---|---|---|---|---|---|"]
    for arm, s in v["arms"].items():
        L.append(f"| {arm} | {pct(s['d20']['rate'])} | {pct(s['d10']['rate'])} | {pct(s['d05']['rate'])} | {s['false_per_pump_month']:.2f} | {pct(s['right_pump'])} | {s['m6']} | {pct(v['m7'][arm])} |")
    L += ["", "## C5 was the demand check the cause? (diagnostic)", "",
          f"**{v['c5']}.** b-light minus b at D = 20 %: {v['c5_gain_points']:.0f} points (supported needs b-light to meet C1b's detection bars and a gain of at least 20; "
          f"falsified if b-light misses the D = 20 % bar while b-unchecked meets it, or the gain is within 10 points)."
          + (f" Falsified by clause {', '.join(map(str, v['c5_falsified_by']))}." if v["c5"] == "falsified" else ""), "",
          "## C6 the check earns its place", "",
          f"M6 b-light {v['arms']['b_light']['m6']} against b-unchecked {v['arms']['b_unchecked']['m6']}: {v['c6']}. Reported, not part of the verdict.", "",
          "## Kill rule", "", f"{kill}.", "",
          "## C4b front end (soft)", "",
          f"M1 precision {pct(fe['m1_precision'])}, recall {pct(fe['m1_recall'])}; M2 median error {100 * fe['m2']['q_kink']['median_abs']:.1f} %; "
          f"M3 {pct(fe['attribution']['m3'])}. Targets: 98 %, 98 %, 3 %, 95 %.", "",
          "## Predictions written before any run (section 6), next to the result", "",
          "| # | Prediction | Result |", "|---|---|---|",
          f"| P1 | M7 b-light >= 95 % (b about 55 %, b-unchecked about 100 %) | b-light {pct(v['m7']['b_light'])}, b {pct(v['m7']['b'])}, b-unchecked {pct(v['m7']['b_unchecked'])} |",
          f"| P2 | b-light detection 93 % at D 20 %, 90 % at D 10 %, 55 % at D 5 % | {pct(p['d20']['rate'])}, {pct(p['d10']['rate'])}, {pct(p['d05']['rate'])} |",
          f"| P3 | median delay 3-5 d at D 20 %, 5-9 d at D 10 % | {d(p['d20'])}, {d(p['d10'])} |",
          f"| P4 | false alarms 0.03 per pump-month; right pump >= 98 % | {p['false_per_pump_month']:.2f}; {pct(p['right_pump'])} |",
          f"| P5 | b: 55-70 % at D 20 %, 40-55 % at D 10 %; b-unchecked 95-100 % at both | b {pct(v['arms']['b']['d20']['rate'])}, {pct(v['arms']['b']['d10']['rate'])}; b-unchecked {pct(v['arms']['b_unchecked']['d20']['rate'])}, {pct(v['arms']['b_unchecked']['d10']['rate'])} |",
          f"| P6 | C1b passes (about 70 %) | {'passes' if v['c1_pass'] else 'fails'} |",
          f"| P7 | C5 supported (about 65 %) | {v['c5']} |",
          f"| P8 | C6 does not pass cleanly; M6 about 55 (b), 28 (b-unchecked), 25-40 (b-light) | C6 {v['c6']}; M6 {v['arms']['b']['m6']}, {v['arms']['b_unchecked']['m6']}, {v['arms']['b_light']['m6']} |", ""]
    return "\n".join(L)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", type=Path, nargs="+", required=True)
    ap.add_argument("--fe", type=Path, nargs="+", required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--study", choices=("1", "1b"), default="1")
    ap.add_argument("--smoke", action="store_true", help="study 1b: label the report as a dev-seed smoke, not a verdict")
    a = ap.parse_args()
    pairs = [p for path in a.arms for p in json.loads((path / "arms.json").read_text())["pairs"].values()]
    v = (decide_1b if a.study == "1b" else decide)(pairs)
    text = report_1b(v, front_end(a.fe), len(a.arms), a.smoke) if a.study == "1b" else report(v, front_end(a.fe), len(a.arms))
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(text + "\n")
    print(v["word"])


if __name__ == "__main__":
    main()
