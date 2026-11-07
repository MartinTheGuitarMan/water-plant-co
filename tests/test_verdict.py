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
