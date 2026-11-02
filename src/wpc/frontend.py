"""Level-only front end for study 1 (docs/success-criteria.md, section 2): two level logs and two tank areas in, pump runs out.

Never imports the simulator and never reads truth; wpc.score does the comparing. Flows are m³/h, levels m, time index = minutes.
Every number here is an arm parameter: tunable on dev seeds, frozen in the amendment before the locked seeds.
"""
from dataclasses import dataclass

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import find_peaks

SPIKE_M = 0.045         # one sample this far from its neighbours is a spike
STEP_M = 0.045          # a jump this big between neighbouring samples is a sensor step
FLAT_MIN = 30           # identical samples for this long: the sensor is stuck
RATE_M_PER_MIN = 0.05   # impossible rate of change
LEVEL_RANGE_M = (0.0, 6.0)

KINK_WINDOW = 15        # minutes either side when searching for slope changes
KINK_MIN_FLOW = 90.0    # m³/h, well above a demand burst, well below a worn pump
EVENT_GAP = 30          # minutes between two events at least
REFINE = 4              # minutes around a peak to place the kink
FIT_WINDOW = 45         # minutes either side of the kink for the flow fit
DEMAND_WINDOW = 30      # minutes before a start and after a stop
RUN_MARGIN = 5          # minutes cut off each end of a run for its slope

CHECK_MARGIN = 30       # minutes around a run that must be clean too
DEMAND_CHANGE = 0.30    # section 2, step 5
LENGTH_RANGE = (0.5, 2.0)   # × median run length so far, section 2, step 5
CROSS_CHECK = 0.15      # reservoir and source flow may differ this much
MIN_RUNS_FOR_LENGTH = 5


@dataclass(frozen=True)
class Event:
    minute: int
    sign: int           # +1 a pump started, -1 it stopped
    flow: float
    confirmed: bool     # both tanks saw it


def clean(raw: np.ndarray) -> np.ndarray:
    """Spikes and stuck stretches become NaN, sensor steps are spliced out. Gaps stay NaN."""
    y = raw.astype(float).copy()
    t = np.arange(len(y))
    ok = ~np.isnan(y)
    if not ok.any():
        return y
    filled = np.interp(t, t[ok], y[ok])
    y[np.abs(y - median_filter(filled, size=5, mode="nearest")) > SPIKE_M] = np.nan
    y[stuck_mask(y)] = np.nan
    i = np.flatnonzero(~np.isnan(y))
    jump = np.diff(y[i])
    is_step = (np.abs(jump) > STEP_M) & (np.diff(i) <= 3)
    y[i[1:]] -= np.cumsum(jump * is_step)
    return y


def stuck_mask(y: np.ndarray) -> np.ndarray:
    same = np.diff(y) == 0
    edges = np.flatnonzero(np.diff(np.concatenate(([0], same.astype(np.int8), [0]))))
    mask = np.zeros(len(y), bool)
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a + 1 >= FLAT_MIN:
            mask[a:b + 1] = True
    return mask


def suspect_mask(raw: np.ndarray, cleaned: np.ndarray) -> np.ndarray:
    """Samples that break the level sanity rule of section 2, step 5: gap, out of range, flat line, impossible rate of change."""
    bad = np.isnan(cleaned) | (raw < LEVEL_RANGE_M[0]) | (raw > LEVEL_RANGE_M[1])
    jump = np.abs(np.diff(raw)) > RATE_M_PER_MIN
    bad[:-1] |= jump
    bad[1:] |= jump
    return bad


def window_slopes(y: np.ndarray, w: int) -> tuple[np.ndarray, np.ndarray]:
    """Least-squares slope (m per minute) of the w samples before each index and from it on, NaN with under half the samples."""
    n = len(y)
    ok = ~np.isnan(y)
    v = np.where(ok, y, 0.0)
    t = np.arange(n, dtype=float) - n / 2

    def total(a: np.ndarray) -> np.ndarray:
        return np.concatenate(([0.0], np.cumsum(a)))

    c0, c1, c2, cy, cty = total(ok * 1.0), total(ok * t), total(ok * t * t), total(v), total(v * t)

    def slope(lo: np.ndarray, hi: np.ndarray) -> np.ndarray:
        num, s1, s2, sy, sty = (c[hi] - c[lo] for c in (c0, c1, c2, cy, cty))
        with np.errstate(divide="ignore", invalid="ignore"):
            out = (num * sty - s1 * sy) / (num * s2 - s1 * s1)
        return np.where(num >= w / 2, out, np.nan)

    i = np.arange(n)
    return slope(np.maximum(i - w, 0), i), slope(i, np.minimum(i + w, n))


def kink(y: np.ndarray, area: float, w: int = KINK_WINDOW) -> np.ndarray:
    before, after = window_slopes(y, w)
    return area * 60 * (after - before)


def find_events(res: np.ndarray, src: np.ndarray, area_res: float, area_src: float) -> list[Event]:
    """A start lifts the reservoir's slope and drops the source's by the same flow. One sensor alone gives an unconfirmed event."""
    kr, ks = kink(res, area_res), -kink(src, area_src)
    both = ~np.isnan(kr) & ~np.isnan(ks)
    k = np.where(both, (kr + ks) / 2, np.where(np.isnan(kr), ks, kr))
    k = np.nan_to_num(k)
    peaks, _ = find_peaks(np.abs(k), height=KINK_MIN_FLOW, distance=EVENT_GAP)
    events = []
    for i in peaks:
        if both[i] and (kr[i] * ks[i] <= 0 or min(abs(kr[i]), abs(ks[i])) < KINK_MIN_FLOW / 2):
            continue
        events.append(Event(int(i), int(np.sign(k[i])), float(abs(k[i])), bool(both[i])))
    return events


def pair_events(events: list[Event]) -> list[tuple[Event, Event]]:
    """Start, stop, start, stop. A start or a stop left without its partner gives no run."""
    pairs, start = [], None
    for e in events:
        if e.sign > 0:
            start = e
        elif start is not None:
            pairs.append((start, e))
            start = None
    return pairs


def hinge_fit(y: np.ndarray, t0: int, area: float, w: int) -> tuple[float, float]:
    """(slope change as a flow, squared error) of a quadratic with a kink at t0: the curvature takes the drift in demand."""
    idx = np.arange(max(t0 - w, 0), min(t0 + w, len(y)))
    idx = idx[~np.isnan(y[idx])]
    t = (idx - t0).astype(float)
    if (t < 0).sum() < w / 2 or (t >= 0).sum() < w / 2:
        return np.nan, np.nan
    x = np.column_stack((np.ones(len(t)), t, t * t, np.maximum(t, 0.0)))
    v = y[idx] - y[idx].mean()
    beta = np.linalg.lstsq(x, v, rcond=None)[0]
    return float(beta[3] * area * 60), float(((v - x @ beta) ** 2).mean())


def place_kink(res: np.ndarray, src: np.ndarray, area_res: float, area_src: float, e: Event, w: int) -> tuple[int, float, float]:
    """The minute within REFINE of the peak that fits both tanks best, and each tank's flow there (positive for a start or a stop)."""
    best = (np.inf, e.minute, np.nan, np.nan)
    for t0 in range(e.minute - REFINE, e.minute + REFINE + 1):
        kr, er = hinge_fit(res, t0, area_res, w)
        ks, es = hinge_fit(src, t0, area_src, w)
        err = np.nansum((er, es))
        if not np.isnan([er, es]).all() and err < best[0]:
            best = (float(err), t0, e.sign * kr, -e.sign * ks)
    return best[1], best[2], best[3]


def stretch_slope(y: np.ndarray, a: int, b: int) -> float:
    a, b = max(a, 0), min(b, len(y))
    t = np.arange(a, b)
    t = t[~np.isnan(y[t])]
    if len(t) < max((b - a) / 2, 3):
        return np.nan
    return float(np.polyfit(t - t.mean(), y[t], 1)[0])


def idle_rise(res: np.ndarray, a: int, b: int) -> float:
    """How far the reservoir climbed between two minutes when no pump was seen. It only falls while idle, so a climb is a missed run."""
    y = res[a + RUN_MARGIN:b - RUN_MARGIN]
    y = y[~np.isnan(y)]
    if not len(y):
        return 0.0
    return float((y - np.minimum.accumulate(y)).max())


def analyse(reservoir: np.ndarray, source: np.ndarray, area_res: float, area_src: float, fit_window: int = FIT_WINDOW) -> list[dict]:
    """All detected runs in time order, accepted or not. `checks` lists what failed; an empty list means accepted."""
    res, src = clean(reservoir), clean(source)
    suspect = suspect_mask(reservoir, res) | suspect_mask(source, src)
    runs: list[dict] = []
    for on, off in pair_events(find_events(res, src, area_res, area_src)):
        start, r_on, s_on = place_kink(res, src, area_res, area_src, on, fit_window)
        stop, r_off, s_off = place_kink(res, src, area_res, area_src, off, fit_window)
        before = stretch_slope(res, start - DEMAND_WINDOW, start)
        after = stretch_slope(res, stop, stop + DEMAND_WINDOW)
        during = stretch_slope(res, start + RUN_MARGIN, stop - RUN_MARGIN)
        tanks = [np.nanmean(p) if not np.isnan(p).all() else np.nan for p in ((r_on, r_off), (s_on, s_off))]
        runs.append({
            "start_min": start,
            "stop_min": stop,
            "q_whole": area_res * 60 * (during - (before + after) / 2),   # the formula in section 2, step 2
            "q_reservoir": tanks[0],
            "q_source": tanks[1],
            "q_kink": float(np.nanmean(tanks)) if not np.isnan(tanks).all() else np.nan,
            "lift": float(np.nanmean(res[start:stop] - src[start:stop])) if (~np.isnan(res[start:stop] - src[start:stop])).any() else np.nan,
            "demand_before": -area_res * 60 * before,
            "demand_after": -area_res * 60 * after,
            "confirmed": on.confirmed and off.confirmed,
        })
    for last, run in zip([None, *runs], runs):
        run["idle_rise"] = idle_rise(res, last["stop_min"], run["start_min"]) if last else 0.0
    lengths: list[int] = []
    for run in runs:
        run["checks"] = failed_checks(run, suspect, lengths)
        lengths.append(run["stop_min"] - run["start_min"])
    return runs


def failed_checks(run: dict, suspect: np.ndarray, lengths: list[int]) -> list[str]:
    """Section 2, step 5, plus the cross-check of step 2 and the two-tank confirmation of step 1."""
    failed = []
    a, b = max(run["start_min"] - CHECK_MARGIN, 0), run["stop_min"] + CHECK_MARGIN
    if suspect[a:b].any():
        failed.append("level")
    if not run["confirmed"]:
        failed.append("unconfirmed")
    d0, d1 = run["demand_before"], run["demand_after"]
    if np.isnan([d0, d1]).any() or abs(d1 - d0) >= DEMAND_CHANGE * (d0 + d1) / 2:
        failed.append("demand")
    if len(lengths) >= MIN_RUNS_FOR_LENGTH:
        typical = float(np.median(lengths))
        if not LENGTH_RANGE[0] * typical <= run["stop_min"] - run["start_min"] <= LENGTH_RANGE[1] * typical:
            failed.append("length")
    qr, qs = run["q_reservoir"], run["q_source"]
    if np.isnan([qr, qs]).any() or abs(qr - qs) >= CROSS_CHECK * (qr + qs) / 2:
        failed.append("cross")
    return failed
