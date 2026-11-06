# Success criteria and pre-registered hypotheses

Written 2026-10-29, **before any simulator or analysis code exists**. Study 1 only: virtual pump sensors, **level-only**, one
plant. Git history is the audit trail. Changes after this commit go only in the *Amendments* section at the bottom, dated, with a
reason. Never edit a threshold, pass rule or hypothesis in place.

All numbers below are invented for a fictional plant. None is taken from a real installation.

## 0. Definitions

- **Event time**: the simulator's clock. "Day", "hour" and "minute" mean event time. Day 1 starts at 00:00 of a Monday.
- **Scenario**: one simulated run of **63 days** (9 weeks) of the plant below, drawn from a seed and a condition.
- **Seeds**: dev seeds **1–5** (building and tuning allowed). **Locked seeds 101–115**: not run, not read and not used for tuning
  before the verdict step (backlog item "Verdict"). Each seed gives one scenario per condition (section 1.6), each with its twin.
  Sub-draws per scenario come from `numpy.random.SeedSequence(seed).spawn(...)` in a fixed order, so a scenario is reproducible
  on its own.
- **Healthy twin**: the same seed, condition and every draw (demand, nuisances, sensor faults, swaps), with wear set to zero.
  Identical to its degraded run up to the wear onset.
- **Pump run**: an interval in which exactly one pump runs, from truth start to truth stop. A run with both pumps or with a burst
  of demand inside it still counts as a run; it is flagged in truth.
- **Pump-month**: 30 days during which one pump is scored for false alarms (section 2).
- **Target machine**: the night host. Numbers from any other host are labelled with it and do not count towards a verdict.

## 1. The plant (simulator, ground truth)

### 1.1 Layout and control
Clear-water tank (source) → two pumps in parallel, one at a time → reservoir (destination) → consumers. Level-based on/off control
on the reservoir: start at **3.00 m**, stop at **4.50 m**. Duty alternates at each start; with probability **0.05** per start the
other pump starts instead (a hidden swap). The analysis knows the setpoints only as something it may estimate, never as input.

### 1.2 Tanks
Vertical cylinders. Reservoir area A_r ~ U[180, 220] m², source area A_s ~ U[130, 170] m², drawn per scenario; the analysis is
given both areas (they are on every site's drawings). Treatment inflow to the source tank: a slow, rate-limited proportional
controller on the source level (tank height 5 m, setpoint ~ U[3.0, 3.5] m), so healthy scenarios never run the source dry or
spill; a scenario that does is void and redrawn with the next spawned sub-seed, logged. The analysis does not know it.

### 1.3 Pumps and system
- Lift H_static = **40 m** (geodetic, fixed) + h_r − h_s.
- System curve: H_sys(Q) = H_static + R·Q², with R set so friction at 200 m³/h is ~ U[4, 8] m.
- Pump curve (new): H(Q) = H0 − k·Q², H0 = **60 m**; k set so pump 1 delivers Q_d ~ U[190, 210] m³/h at 47 m; pump 2's Q_d is
  pump 1's × U[0.97, 1.03].
- Flow is the intersection of the two curves, recomputed every internal step (10 s Euler, exact water balance).
- **Wear** (one pump only, chosen at random): H_worn(Q) = H0 − k·(Q / (1 − d(t)))². So d is the flow loss **at equal head**;
  the flow loss at the operating point is smaller and is logged in truth next to d. d(t) = 0 before onset, then rises linearly to
  its final value D over the ramp, then stays.
- Onset day ~ U[22, 35]. Ramp: **3 days** (fast) or **14 days** (slow).

### 1.4 Demand
Mean ~ U[70, 90] m³/h per scenario. Daily shape with a morning (07:00) and an evening (19:00) peak, peak factor 1.6, night
factor 0.4; weekends shift the morning peak two hours later; multiplicative AR(1) noise (sd 8 %, 1 h correlation). Bursts
(firefighting, a burst main): Poisson, on average one per 20 days, +40 to +80 m³/h for 1–4 h.

### 1.5 Level sensors
One per tank. Logged every **60 s**, quantised to **1 cm**, Gaussian noise sd **0.5 cm** before quantising. Faults, drawn per
sensor at one per 10 days on average: spike (one sample, ±10–50 cm), stuck (1–12 h), drift (0.5 cm/h for 1–3 days), step
(±5–20 cm, permanent), dropout (1–24 h of missing samples). Every fault is logged in truth.

### 1.6 Conditions and nuisances
- **Six degraded conditions** per seed: D ∈ {**5 %, 10 %, 20 %**} × ramp {3 days, 14 days}. Each has its healthy twin.
- Nuisances, drawn independently per scenario (shared with the twin): a **leak** from the reservoir (+5 to +10 m³/h from a day
  ~ U[15, 60]) with p = 0.3; **demand growth** (+10 % linearly over 30 days from a day ~ U[15, 30]) with p = 0.3; at least one
  sensor fault forced into **days 1–14** with p = 0.5.
- Dev: 5 seeds × 6 conditions = 30 degraded + 30 twins. Locked: 15 seeds × 6 = 90 degraded + 90 twins.

### 1.7 Simulator integrity (hard requirements, unit-tested)
- Same seed + condition ⇒ identical level-log hash and identical truth log.
- Water balance per tank: inflow − outflow integrated = volume change, relative error < 1e-6. A scenario that fails is void.
- Twin identity: degraded run and twin are sample-identical before onset.

## 2. What the analysis sees and the arms

**Input to every arm: the two logged level series and the two tank areas. Nothing else.** No pump states, setpoints, currents,
flows, demand or truth.

Shared front end (arms b and c; arm a uses only its first step):
1. **Run detection** from slope changes in the reservoir level, confirmed by the opposite change in the source level.
2. **Per-run flow**: Q̂ = A_r × (reservoir slope during the run − demand slope), the demand slope interpolated from the stretches
   before the start and after the stop; cross-checked against the source tank.
3. **Lift** per run: mean of h_r − h_s during the run (the 40 m offset cancels when comparing runs).
4. **Pump attribution**: alternation, corrected by each pump's flow signature from the reference.
5. **Run checks**: a run is accepted only if no sample in or around it fails a level sanity rule (out of range, impossible rate
   of change, flat line ≥ 30 min while level should move, gap), the demand before and after differ by < 30 %, and its length is
   within 0.5–2× the median run length so far.

Arms:
- **(a) Online-adaptive** (the Skylink trap): per-cycle fill time (start to stop), no attribution, against an EWMA baseline that
  keeps adapting; plant-level alarms. Expected to adapt slow wear away.
- **(b) Frozen checked reference, per pump**: per pump, fit Q̂ against lift on accepted runs in the **reference window, days 1–14**
  (extended day by day up to day 21 until each pump has ≥ 8 accepted runs; if not reached, the pump is "no reference" and every
  later miss on it counts). Then freeze. Health = lift-corrected flow deficit 1 − Q̂ / Q_ref(lift); alarm on a persistent deficit.
- **(b-unchecked)**: arm (b) with the run checks off in the reference window only. Exists to test the Skylink C9 lesson.
- **(c) Pump vs pump**: ratio of the two pumps' lift-corrected flows (rolling, matched lift) against the same ratio in the
  reference window; the alarm names the pump whose share fell.

Arm parameters (slope windows, EWMA rate, deficit threshold, persistence, rolling length) may be tuned **on dev seeds only** and
are frozen in a dated amendment before any locked seed is run. That amendment also names the **primary arm** (b or c), chosen on
dev seeds. No model arms in study 1, so no model twins are needed.

## 3. Metrics

Scored from the end of each pump's reference window to day 63.
- **M1 Run detection**: precision and recall against truth runs (start and stop each within ±5 min).
- **M2 Flow estimate**: median |Q̂ − Q_true| / Q_true over accepted runs, Q_true = truth mean flow during the run.
- **M3 Attribution**: share of detected runs given to the right pump.
- **M4 Detection** (degraded runs): detected = an alarm on the worn pump (arm a: any alarm) after onset. **Delay** = days from onset
  to that first alarm. Detection rate per condition.
- **M5 False alarms**: alarm episodes on healthy twins (both pumps), on the unworn pump in degraded runs, and on the worn pump before
  onset, per pump-month. An alarm on the wrong pump is a false alarm, and a miss unless the worn pump also alarms.
- **M6 Reference poisoning**: in scenarios with a forced fault in days 1–14, misses plus false-alarm episodes, arm (b) vs
  (b-unchecked).
- Every rate is reported with a Wilson 95 % interval; pass rules use the point estimate. Every number in a verdict comes from
  locked seeds.

## 4. Criteria and pass rules

- **C1 Wear detected from levels alone** (the study's question), primary arm, locked seeds:
  - D = 20 %: detection ≥ **90 %**, median delay ≤ **7 days**;
  - D = 10 %: detection ≥ **70 %**, median delay ≤ **14 days**;
  - false alarms ≤ **0.5 per pump-month**, pooled over all scored pump time;
  - of the detections, ≥ **90 %** name the right pump.
  D = 5 % has no pass rule; it is reported as the smallest-loss probe.
- **C2 Frozen beats adaptive**: on slow-ramp conditions with D ≥ 10 %, the primary arm's detection rate exceeds arm (a)'s by
  ≥ **20 percentage points**.
- **C3 The check earns its place**: on scenarios with a forced reference-window fault, arm (b) has at most **half** the M6 count
  of arm (b-unchecked), or both are zero (then reported as "not tested").
- **C4 Front end sound** (soft targets, reported, no verdict depends on them alone): M1 precision and recall ≥ 98 %, M2 ≤ 3 %,
  M3 ≥ 95 %.

## 5. Verdict wording (fixed in advance)

- **"Yes: tank levels alone detect pump wear"** = C1 passes.
- **"No"** = every arm detects < **50 %** at D = 20 %.
- Otherwise **"not shown"**, with the measured numbers and the part of C1 that failed.
- C2 and C3 are reported as their own findings next to the verdict. A negative result is a result.

## 6. Pre-registered hypotheses (guesses before any run; direction matters more than size)

| # | Hypothesis |
|---|---|
| H1 | Run detection reaches ≥ 98 % precision and recall outside sensor faults; stuck and dropout faults cause most of the misses. |
| H2 | Median flow error ≤ 3 %; the worst runs are those with a demand burst inside them. |
| H3 | Attribution ≥ 95 %; nearly all errors are hidden swaps when the pumps differ by < 2 % and wear has not started. |
| H4 | Arm (b) passes C1 at D = 20 % and at D = 10 % with the fast ramp; the slow 10 % ramp is detected with a median delay of 9–13 days. D = 5 % is detected in < 50 % of runs. |
| H5 | Arm (c) has fewer false alarms than (b) under leaks and demand growth, with similar detection, and is named primary. |
| H6 | Arm (a) detects < 40 % of slow 10 % ramps and raises > 1 false alarm per pump-month on scenarios with a leak or demand growth. |
| H7 | Without the check, ≥ 20 % of scenarios with a reference-window fault get a biased reference (a miss or a false alarm); the check halves that (C3 passes). |
| H8 | Run detection and per-run flow still work at the 1 cm resolution, but a 5 cm resolution would break the D = 10 % slow ramp (not tested in study 1; a later arm). |

## 7. Design choices that bind the experiment

- The simulator owns event time and the truth log; the analysis never imports from the simulator, only reads its level logs.
- Compute runs on the night host only (`docs/daily-loop.md`); tests may run on the day host.
- No tuning on locked seeds, and no re-running a locked seed for a better number. Every locked-seed run is logged in `JOURNAL.md`.
- Richer signals (pump states, current, setpoints, flow meters) and small-model arms are later studies, each with its own amendment.

## Amendments

### 2026-11-01: per-run flow measured at the kinks (section 2, step 2)
**Change.** Q̂ for arms (b), (b-unchecked) and (c) becomes the mean of the flow steps at a run's start and stop, each read from a local
fit (quadratic with a kink at the event, ±45 min) in both tanks: A_r × the reservoir's slope change and A_s × the source's. The
cross-check against the source tank stays, now as reservoir flow against source flow. The whole-run formula of step 2 stays in the
scores as `q_whole`, so the comparison remains visible.
**Reason.** On dev seeds 1-5 (60 scenarios, accepted runs, day 14 on) the formula as written has a median error of 10.8 % and a bias
of -9.4 %, against a 3 % target (C4). The run check only accepts runs whose demand is similar before and after, which picks runs
across a demand peak: there the interpolated demand is too low, by 8 % of the flow on average. The kink estimate has a median error of
1.1 % and a bias of 0.0 %, because demand barely moves across a kink.
**Not changed.** No threshold, pass rule, verdict wording, hypothesis or seed. The 30 % demand check in step 5 stands as written. No
locked seed was run or read. Arm parameters, including the fit window, stay tunable until the freeze amendment.

### 2026-11-02: pump signature from recent runs, not from the reference (section 2, step 4)
**Change.** Attribution stays alternation corrected by each pump's flow signature, but the signature is the median lift-corrected
flow of that pump's last 6 runs, not a value frozen in the reference. A run is moved to the other pump only as an isolated swap:
its flow fits the other pump, and that turn's previous run was not moved. Labels use earlier runs only. Attribution has no way to
repair a lost step.
**Reason.** Step 4 needs a signature before the reference exists, since the reference is built per pump from attributed runs. A frozen
signature would also misread wear as swaps, because a worn pump's flow moves away from it, which is the signal the arms need. On dev
seeds 1-5, label repairs (both tried) lowered M3 from 94.0 % to 93.0 % and 89.8 %, and the worst scenario to 39.6 %.
**Not changed.** No threshold, pass rule, verdict wording, hypothesis or seed; the M3 target stays 95 %. No locked seed was run or read.
Arm parameters stay tunable until the freeze amendment.

### 2026-11-06: freeze of arm parameters and the primary arm (section 2, last paragraph)
**Change.** Frozen before any locked seed is run, chosen on dev seeds 1-5 only:
- **Primary arm: (b)**, the frozen checked reference as written (the 30 % demand check in step 5 stays). Alarm: the median of the pump's last **N = 5**
  lift-corrected deficits is over **T = 5 %**; the reference window, its extension and the Q_ref fit stay as in section 2.
- **Arm (c):** same checked reference, N = 5, T = 5 % (deficit of one pump over the other's), read only when both pumps have equally many runs.
- **Arm (a):** EWMA rate alpha = 0.1, N = 9 latest fill-time deviations, T = 25 %, scored from day 14, plant level. This is the setting whose false alarms
  (0.19 per pump-month) are nearest the primary arm's allowance, so C2 compares like with like.
- **(b-unchecked):** the same N = 5, T = 5 %, run checks off in the reference window only. It is a secondary arm for C3 and for reporting; it never replaces the primary arm.
**Reason.** On dev seeds (30 wear runs, 60 scenarios): (b) at 5 %/5 has 0.06 false alarms per pump-month, 100 % right pump and 13/30 detections (the lower 4 %/5
gives 0.34 false and no more detections, since 15 of the 17 misses are pumps with no reference); (c) is quieter but detects 8/30, so it is not primary (H5 holds for
false alarms, not for detection). Arm (a) has no setting that is both quiet and tied to wear size (journal 2026-11-05).
**Read in advance.** With the demand check as written, (b) will probably not reach C1's D = 20 % detection of 90 %; the expected verdict is "not shown", with
(b-unchecked) reported next to it. The owner's question on the demand check is open; if it is answered before the verdict step, a separate dated amendment
follows, before any locked seed is run.
**Not changed.** No pass-rule threshold, verdict wording, hypothesis, seed or the demand check. No locked seed was run or read.
