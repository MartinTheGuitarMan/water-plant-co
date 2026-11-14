"""Arm (b) of study 1 (docs/success-criteria.md, section 2): a frozen checked reference per pump, and alarms on a lasting deficit.

Arm (b-unchecked) is the same with the run checks off in the reference window only. Labels come from wpc.attribute and are arbitrary;
wpc.armscore maps them to the true pumps. Every number here is an arm parameter: tunable on dev seeds, frozen in the amendment
before the locked seeds.
"""
import numpy as np

from wpc import attribute

WINDOW_DAYS = (14, 21)  # section 2, arm (b): days 1-14, extended day by day up to day 21
MIN_RUNS = 8
THRESHOLD = 0.05        # deficit 1 - Q/Q_ref(lift) that counts
PERSIST = 5             # the median of this many of the pump's latest runs must be over the threshold


LIGHT_CHECKS = frozenset({"level", "unconfirmed", "cross"})   # study 1b, section 2.2: sensor-fault screens only


def in_reference(run: dict, checked: bool | str) -> bool:
    """Accepted for the reference window.

    checked=True: every check passed, arm (b). checked="light": level sanity, two-tank confirmation and flow cross-check only, arm
    (b-light) of study 1b; the demand band and the length range are not read. checked=False: any run with a flow and a lift, (b-unchecked).
    """
    has_numbers = not np.isnan([run["q_kink"], run["lift"]]).any()
    if checked == "light":
        return has_numbers and not LIGHT_CHECKS.intersection(run["checks"])
    return has_numbers and (not run["checks"] if checked else True)


def build(runs: list[dict], labels: list[int], checked: bool | str = True) -> dict:
    """Per label: the day the window closed and the fit Q_ref = q0 + slope × lift, or None for a pump with no reference.

    The slope is shared by both pumps (each pump's mean taken out first), because one pump's runs in a window span little lift.
    """
    picked = {0: [], 1: []}
    end = {}
    for day in range(WINDOW_DAYS[0], WINDOW_DAYS[1] + 1):
        for p in (0, 1):
            if p in end:
                continue
            picked[p] = [r for r, lab in zip(runs, labels) if lab == p and r["stop_min"] <= day * 1440 and in_reference(r, checked)]
            if len(picked[p]) >= MIN_RUNS:
                end[p] = day
    q = {p: np.array([r["q_kink"] for r in picked[p]]) for p in (0, 1)}
    lift = {p: np.array([r["lift"] for r in picked[p]]) for p in (0, 1)}
    dq = np.concatenate([q[p] - np.median(q[p]) for p in end] + [np.array([])])
    dl = np.concatenate([lift[p] - np.median(lift[p]) for p in end] + [np.array([])])
    slope = float(np.polyfit(dl, dq, 1)[0]) if len(dl) >= 4 and dl.std() > 0 else 0.0
    out: dict = {}
    for p in (0, 1):
        if p not in end:
            out[p] = None
            continue
        out[p] = {"end_day": end[p], "q0": float(np.median(q[p] - slope * lift[p])), "slope": slope, "runs": len(picked[p])}
    return out


def deficits(runs: list[dict], labels: list[int], ref: dict) -> list[tuple[int, int, float]]:
    """(label, start minute, deficit) for every usable run after its pump's window, in time order."""
    out = []
    for r, lab in zip(runs, labels):
        f = ref[lab]
        if f is None or r["start_min"] < f["end_day"] * 1440 or not attribute.usable(r):
            continue
        out.append((lab, r["start_min"], 1 - r["q_kink"] / (f["q0"] + f["slope"] * r["lift"])))
    return out


def alarms(series: list[tuple[int, int, float]], threshold: float = THRESHOLD, persist: int = PERSIST) -> list[dict]:
    """Alarm episodes: a stretch of runs in which the median of the pump's latest `persist` deficits is over the threshold."""
    recent: dict = {0: [], 1: []}
    open_: dict = {}
    episodes = []
    for lab, minute, d in series:
        recent[lab] = (recent[lab] + [d])[-persist:]
        on = len(recent[lab]) == persist and float(np.median(recent[lab])) > threshold
        if on and lab not in open_:
            open_[lab] = {"label": lab, "start_min": minute, "stop_min": minute}
            episodes.append(open_[lab])
        elif on:
            open_[lab]["stop_min"] = minute
        elif lab in open_:
            del open_[lab]
    return episodes


def relative_alarms(series: list[tuple[int, int, float]], threshold: float = THRESHOLD, persist: int = PERSIST) -> list[dict]:
    """Arm (c), pump vs pump: the median of each pump's latest `persist` deficits against the other pump's.

    The alarm names the pump whose share fell: its median deficit is over the other's by more than the threshold. Both pumps need
    `persist` deficits first, and it is read only when the pumps have equally many runs. A shift that hits both pumps alike (a leak, demand growth) cancels in the difference.
    """
    recent: dict = {0: [], 1: []}
    count = {0: 0, 1: 0}
    open_: dict = {}
    episodes = []
    for lab, minute, d in series:
        recent[lab] = (recent[lab] + [d])[-persist:]
        count[lab] += 1
        if len(recent[0]) < persist or len(recent[1]) < persist or count[lab] > count[1 - lab]:
            continue  # compare only when the pumps have equally many runs, so a shift one pump meets first is not read as a gap
        gap = float(np.median(recent[0])) - float(np.median(recent[1]))
        for p, on in ((0, gap > threshold), (1, -gap > threshold)):
            if on and p not in open_:
                open_[p] = {"label": p, "start_min": minute, "stop_min": minute}
                episodes.append(open_[p])
            elif on:
                open_[p]["stop_min"] = minute
            elif p in open_:
                del open_[p]
    return episodes
