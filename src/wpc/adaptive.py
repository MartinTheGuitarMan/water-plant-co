"""Arm (a) of study 1 (docs/success-criteria.md, section 2): online-adaptive, the Skylink trap.

Per-cycle fill time (a run's start to stop), no attribution, no checks, against an EWMA baseline that keeps adapting. A run that
fills slower than the baseline gives a positive deviation; the alarm is plant-level: the median of the latest `persist` deviations is
over the threshold. Expected to adapt slow wear away. Every number is an arm parameter: tunable on dev seeds, frozen in the amendment
before the locked seeds.
"""
import numpy as np

START_DAY = 14   # scored from day 14, the earliest end of the other arms' reference window
ALPHA = 0.1      # EWMA rate per run


def fill_series(runs: list[dict], alpha: float = ALPHA) -> list[tuple[int, float]]:
    """(start minute, fill time over the baseline - 1) for every two-tank-confirmed run, the baseline taken before the run is added."""
    out, base = [], None
    for r in runs:
        if not r["confirmed"]:
            continue
        t = float(r["stop_min"] - r["start_min"])
        if t <= 0:
            continue
        if base is not None and r["start_min"] >= START_DAY * 1440:
            out.append((r["start_min"], t / base - 1))
        base = t if base is None else (1 - alpha) * base + alpha * t
    return out


def alarms(series: list[tuple[int, float]], threshold: float, persist: int) -> list[dict]:
    """Plant-level alarm episodes: the median of the latest `persist` deviations is over the threshold."""
    recent: list[float] = []
    episode = None
    episodes = []
    for minute, d in series:
        recent = (recent + [d])[-persist:]
        on = len(recent) == persist and float(np.median(recent)) > threshold
        if on and episode is None:
            episode = {"label": None, "start_min": minute, "stop_min": minute}
            episodes.append(episode)
        elif on:
            episode["stop_min"] = minute
        else:
            episode = None
    return episodes
