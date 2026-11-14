"""Verdict rules on hand-made scenario rows."""
from wpc import verdict


def row(detected=None, delay=None, false=0, months=1.0):
    r = {"months": months, "false": false, "no_reference": 0}
    if detected is not None:
        r.update(detected=detected, delay=delay, first_right=True, worn_has_reference=True)
    return r


def pairs(b_hit, a_hit=False):
    out = []
    for d in (0.05, 0.10, 0.20):
        for ramp in (3, 14):
            def arms(deg):
                hit = {"b": b_hit, "a": a_hit}
                return {arm: {verdict.FROZEN[arm]: row(hit.get(arm, True) if deg else None, 3.0) if deg else row()}
                        for arm in verdict.FROZEN}
            cond = {"d": d, "ramp": ramp, "forced_fault": False, "leak": False, "growth": False}
            out.append({"degraded": {**cond, "arms": arms(True)}, "twin": {**cond, "arms": arms(False)}})
    return out


def test_yes_when_the_primary_arm_hits_everything():
    v = verdict.decide(pairs(True))
    assert v["word"] == "Yes: tank levels alone detect pump wear" and v["c1_pass"]


def test_not_shown_when_primary_misses_but_another_arm_detects():
    assert verdict.decide(pairs(False))["word"] == "Not shown"


def test_no_when_every_arm_misses_at_d20():
    p = pairs(False)
    for pr in p:
        for arm in verdict.FROZEN:
            pr["degraded"]["arms"][arm][verdict.FROZEN[arm]]["detected"] = False
    assert verdict.decide(p)["word"] == "No"


def test_c2_gap_and_c3_not_tested():
    v = verdict.decide(pairs(True, False))
    assert v["c2_gap"] == 1.0 and v["c2_pass"] and v["c3"] == "not tested"


# --- study 1b: C1b, C5, C6, kill rule, M7 ---

def pairs_1b(hits, false=None, first_right=True, forced=False, no_ref=None):
    """20 degraded runs per D level (2 ramps x 10) for arms b_light, b, b_unchecked; hits = {arm: (k of 20 at D 20 %, k of 20 at D 10 and 5 %)}.

    120 scenario rows of one pump-month each. `false` = {arm: false alarms on the first twin of every ramp and D (6 twins)}.
    With `forced`, the first scenario of each ramp and D carries a forced fault (6 of them)."""
    out = []
    for d, which in ((0.20, 0), (0.10, 1), (0.05, 1)):
        for ramp in (3, 14):
            for i in range(10):
                j = i + (10 if ramp == 14 else 0)

                def arms(deg):
                    a = {}
                    for arm in verdict.FROZEN_1B:
                        r = row(j < hits[arm][which] if deg else None, 3.0) if deg else row()
                        if deg:
                            r["first_right"] = first_right
                        else:
                            r["false"] = (false or {}).get(arm, 0) if i == 0 else 0
                        ref = {"0": None if (no_ref or {}).get(arm) else {"end_day": 14}, "1": {"end_day": 14}}
                        a[arm] = {verdict.FROZEN_1B[arm]: r, "reference": ref}
                    return a
                cond = {"d": d, "ramp": ramp, "forced_fault": forced and i == 0, "leak": False, "growth": False}
                out.append({"degraded": {**cond, "arms": arms(True)}, "twin": {**cond, "arms": arms(False)}})
    return out


def test_1b_helper_makes_the_intended_counts():
    v = verdict.decide_1b(pairs_1b({"b_light": (20, 14), "b": (8, 8), "b_unchecked": (20, 20)}))
    assert v["arms"]["b_light"]["d20"]["rate"] == 1.0 and v["arms"]["b"]["d20"]["rate"] == 0.4
    assert v["arms"]["b_light"]["d10"]["rate"] == 0.7 and v["arms"]["b_unchecked"]["d05"]["rate"] == 1.0


def test_1b_yes_and_c5_supported():
    v = verdict.decide_1b(pairs_1b({"b_light": (19, 15), "b": (11, 9), "b_unchecked": (20, 20)}))
    assert v["word"].startswith("Yes with a light check") and v["c1_pass"]
    assert v["c5"] == "supported" and v["killed"] == []


def test_1b_c5_gain_of_exactly_20_supports_and_exactly_10_falsifies():
    v = verdict.decide_1b(pairs_1b({"b_light": (18, 14), "b": (14, 9), "b_unchecked": (20, 20)}))
    assert v["c1_pass"] and v["c5_gain_points"] == 20 and v["c5"] == "supported"
    v = verdict.decide_1b(pairs_1b({"b_light": (18, 14), "b": (16, 9), "b_unchecked": (20, 20)}))
    assert v["c1_pass"] and v["c5_gain_points"] == 10 and v["c5"] == "falsified" and v["c5_falsified_by"] == [2]
    v = verdict.decide_1b(pairs_1b({"b_light": (18, 14), "b": (15, 9), "b_unchecked": (20, 20)}))
    assert v["c5_gain_points"] == 15 and v["c5"] == "inconclusive"


def test_1b_c5_falsified_when_light_misses_but_unchecked_meets_the_bar():
    v = verdict.decide_1b(pairs_1b({"b_light": (15, 10), "b": (5, 5), "b_unchecked": (20, 20)}))
    assert not v["c1_pass"] and v["word"] == "Not shown" and v["c5"] == "falsified" and v["c5_falsified_by"] == [1]


def test_1b_c5_inconclusive_when_light_misses_and_so_does_unchecked():
    v = verdict.decide_1b(pairs_1b({"b_light": (15, 10), "b": (5, 5), "b_unchecked": (17, 15)}))
    assert v["c5"] == "inconclusive" and v["word"] == "Not shown"


def test_1b_no_when_every_arm_detects_under_half():
    v = verdict.decide_1b(pairs_1b({"b_light": (9, 9), "b": (5, 5), "b_unchecked": (9, 9)}))
    assert v["word"] == "No" and "light check failed" in v["killed"]
    assert verdict.decide_1b(pairs_1b({"b_light": (9, 9), "b": (5, 5), "b_unchecked": (10, 9)}))["word"] == "Not shown"


def test_1b_kill_rule_false_alarms_or_wrong_pump_means_check_was_needed():
    hits = {"b_light": (20, 20), "b": (5, 5), "b_unchecked": (20, 20)}
    v = verdict.decide_1b(pairs_1b(hits, false={"b_light": 10}))       # 60 false over 120 pump-months: 0.5 exactly, not over
    assert v["killed"] == [] and v["c1_pass"]
    v = verdict.decide_1b(pairs_1b(hits, false={"b_light": 11}))
    assert v["killed"] == ["check was needed"] and not v["c1_pass"] and v["word"] == "Not shown"
    v = verdict.decide_1b(pairs_1b(hits, first_right=False))
    assert v["killed"] == ["check was needed"] and not v["c1"]["right_pump"]


def test_1b_c6_not_tested_pass_and_fail():
    hits = {"b_light": (20, 20), "b": (5, 5), "b_unchecked": (20, 20)}
    assert verdict.decide_1b(pairs_1b(hits, forced=True))["c6"] == "not tested"
    v = verdict.decide_1b(pairs_1b(hits, forced=True, false={"b_unchecked": 4}))
    assert v["arms"]["b_light"]["m6"] == 0 and v["arms"]["b_unchecked"]["m6"] == 24 and v["c6"] == "pass"
    v = verdict.decide_1b(pairs_1b(hits, forced=True, false={"b_light": 4, "b_unchecked": 4}))
    assert v["c6"] == "fail"
    v = verdict.decide_1b(pairs_1b(hits, forced=True, false={"b_light": 2, "b_unchecked": 4}))
    assert v["c6"] == "pass"       # exactly half


def test_1b_m7_counts_pumps_with_a_reference_per_arm():
    v = verdict.decide_1b(pairs_1b({"b_light": (20, 20), "b": (5, 5), "b_unchecked": (20, 20)}, no_ref={"b": True}))
    assert v["m7"]["b"] == 0.5 and v["m7"]["b_light"] == 1.0


def test_1b_report_names_the_verdict_and_the_predictions():
    fe = {"m1_precision": 1.0, "m1_recall": 1.0, "m2": {"q_kink": {"median_abs": 0.011}}, "attribution": {"m3": 0.95}}
    v = verdict.decide_1b(pairs_1b({"b_light": (19, 15), "b": (11, 9), "b_unchecked": (20, 20)}))
    text = verdict.report_1b(v, fe, 30)
    assert "Yes with a light check" in text and "C5" in text and "P8" in text and "study 1's verdict (not shown) is unchanged" in text


def test_1b_smoke_report_says_it_is_not_a_verdict():
    fe = {"m1_precision": 1.0, "m1_recall": 1.0, "m2": {"q_kink": {"median_abs": 0.011}}, "attribution": {"m3": 0.95}}
    v = verdict.decide_1b(pairs_1b({"b_light": (19, 15), "b": (11, 9), "b_unchecked": (20, 20)}))
    text = verdict.report_1b(v, fe, 5, smoke=True)
    assert "not a verdict" in text.splitlines()[0] + text.splitlines()[2] and "have not been run" in text
