"""Pump attribution for study 1 (docs/success-criteria.md, section 2, step 4): which pump made each detected run, from levels alone.

Alternation first, corrected by each pump's recent flow. Labels 0 and 1 are arbitrary: nothing level-only says which pump is which,
so wpc.score maps them to the true pumps. Causal: a run's label uses only earlier runs. Every number here is an arm parameter:
tunable on dev seeds, frozen in the amendment before the locked seeds.
"""
from collections import deque

import numpy as np

LIFT_FIT_DAYS = 14      # the flow-against-lift slope comes from these days, before any wear can start
HISTORY = 6             # runs per pump behind the signature; short, so it follows wear
MIN_HISTORY = 3
SWAP_PRIOR = 0.05       # section 1.1 gives the size of it, the analysis only assumes hidden swaps are rare
MIN_SIGMA = 1.0         # m³/h, floor for the flow noise
SLIP_EVIDENCE = 6.0     # log-odds, summed run by run, that the alternation lost a step (a run nobody saw)
UNTRUSTED = {"level", "cross", "unconfirmed"}


def usable(run: dict) -> bool:
    return not UNTRUSTED & set(run["checks"]) and not np.isnan([run["q_kink"], run["lift"]]).any()


def lift_slope(runs: list[dict]) -> float:
    """m³/h per m of lift, with each alternation turn's mean removed so a difference between the pumps does not leak in."""
    picked = [(i % 2, r["q_kink"], r["lift"]) for i, r in enumerate(runs) if usable(r) and r["start_min"] < LIFT_FIT_DAYS * 1440]
    if len(picked) < 4:
        return 0.0
    turn, q, lift = (np.array(c, float) for c in zip(*picked))
    for t in (0, 1):
        if (turn == t).any():
            q[turn == t] -= np.median(q[turn == t])
            lift[turn == t] -= np.median(lift[turn == t])
    keep = np.abs(q) <= 3 * max(1.4826 * np.median(np.abs(q)), MIN_SIGMA)
    if lift[keep].std() == 0:
        return 0.0
    return float(np.polyfit(lift[keep], q[keep], 1)[0])


def flow_noise(runs: list[dict], slope: float) -> float:
    """Spread of the lift-corrected flow against the same turn's previous run, from the usable runs of the fit days."""
    last: dict = {}
    steps = []
    for i, r in enumerate(runs):
        if usable(r) and r["start_min"] < LIFT_FIT_DAYS * 1440:
            c = r["q_kink"] - slope * r["lift"]
            if i % 2 in last:
                steps.append(c - last[i % 2])
            last[i % 2] = c
    return max(1.4826 * float(np.median(np.abs(steps))) / np.sqrt(2), MIN_SIGMA) if steps else MIN_SIGMA


def attribute(runs: list[dict]) -> list[int]:
    """One label per run, in time order. A swap is one run out of turn: the turn order carries on behind it, as duty does."""
    slope = lift_slope(runs)
    sigma = flow_noise(runs, slope)
    threshold = np.log((1 - SWAP_PRIOR) / SWAP_PRIOR)
    history: tuple[deque, deque] = deque(maxlen=HISTORY), deque(maxlen=HISTORY)
    labels: list[int] = []
    turn = 0
    swapped_last = [False, False]    # was this pump's previous turn called a swap?
    slip = 0.0
    for r in runs:
        label = turn
        if usable(r):
            c = r["q_kink"] - slope * r["lift"]
            if min(len(history[0]), len(history[1])) >= MIN_HISTORY:
                on_turn, other = (float(np.median(history[p])) for p in (turn, 1 - turn))
                evidence = ((c - on_turn) ** 2 - (c - other) ** 2) / (2 * sigma ** 2)
                # Clipped at what a run sitting exactly on either pump can show, so one worn pump's turns cannot outvote the
                # other's: wear moves one turn, a lost step moves both.
                limit = (on_turn - other) ** 2 / (2 * sigma ** 2)
                slip = max(0.0, slip + float(np.clip(evidence, -limit, limit)))
                if slip >= SLIP_EVIDENCE:
                    turn, label, slip = 1 - turn, 1 - turn, 0.0
                elif evidence > threshold and abs(c - other) <= 3 * sigma and not swapped_last[turn]:
                    label = 1 - turn    # the same turn twice over, or a flow off both pumps, is no swap: that pump moved, follow it
            if label == turn:           # a run called a swap stays out, so a wrong call cannot blur the other pump's signature
                history[label].append(c)
        swapped_last[turn] = label != turn
        labels.append(label)
        turn = 1 - turn
    return labels
