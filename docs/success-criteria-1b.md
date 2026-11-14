# Study 1b pre-registration: does a lighter reference check fix the starved reference?

**APPROVED 2026-11-14 by the owner ("Approve Water Plant Co", in answer to "Approve study 1b with the three default answers?"); the three open questions take their recommended defaults. Nothing in this study has been run. No code for it exists yet.** It takes
effect only when the owner approves it in chat; the approval is then recorded in the *Amendments* section and the commit that
merges it. Until then it may be edited. After approval, changes go only in the dated *Amendments* section, with a reason; never edit
a threshold, pass rule or hypothesis in place. Git history is the audit trail.

TLDR: Study 1b tests one change, a lighter reference check that screens sensor faults only and drops the 30 % demand band, on 30 new locked seeds, because study 1's primary arm failed (63 % of 20 % wear found, bar 90 %) while the unchecked arm found 100 %; the outcome is open, and study 1's verdict stays "not shown".

All numbers below are invented for a fictional plant. None is taken from a real installation. Everything not changed here is as in
`docs/success-criteria.md` (the plant, the simulator, the front end after its amendments, the metrics, the Wilson intervals).

## In plain words (for the owner)

- **What happened.** Study 1 asked: can tank levels alone tell us a pump is wearing? Verdict: "not shown". The method itself looked
  fine, but a safety check we wrote in advance (skip any pump run where demand changed by 30 % or more) threw away three runs in four.
  Half the pumps never got a trustworthy "healthy" reference, so their wear was never caught. The same method with the check
  switched off caught every 20 % and 10 % wear case, with almost no false alarms.
- **What stays.** Study 1's verdict is unchanged: *not shown, as registered.* We do not get to say the unchecked arm "won", because
  we picked the checked arm as primary before looking, and the unchecked arm was only a side comparison.
- **What 1b is.** A new study, on new simulated plants, with one change: keep the check, but make it lighter. It throws out runs
  where a level sensor looks broken, and no longer throws out runs because demand moved. The old checked arm and the unchecked arm
  run alongside, as comparisons only.
- **The bars are the same** as study 1 (90 % of 20 % wear, 70 % of 10 % wear, few false alarms, right pump named), so the two studies
  compare directly.
- **Why this is a fair test and not a re-reading.** The idea came from looking at study 1's locked results. That is allowed to
  inspire a new study but cannot count as its proof, so the proof comes only from 30 seeds nobody has run or read.
- **Possible outcomes.** (1) It works: "yes, with a light check". (2) It still misses: then the demand band was not the whole story,
  and we say so. (3) It lets bad references in and false alarms rise: then the heavy check was doing real work.
- **What I need from you:** approval of the criteria below, or changes; and answers to the three questions at the end.

## 1. Why 1b exists (stated honestly)

- Study 1 (locked seeds 101-115, run once 2026-11-07, `reports/verdict-study1.md`): primary arm (b) detected 63 % at D = 20 %
  (bar 90 %) and 47 % at D = 10 % (bar 70 %). Verdict **"not shown"**. C2 and C3 also failed. That verdict **stands unchanged**.
- The cause, as measured: the 30 % demand check (step 5 of section 2) rejected 76 % of runs on dev seeds (journal 2026-11-01), so
  only 53 % of pumps had a reference at the freeze, and every miss was a pump with no reference. Arm (b-unchecked) on the same locked
  seeds: 100 % at D = 20 % and D = 10 %, 60 % at D = 5 %, 0.02 false alarms per pump-month.
- (b-unchecked) was a secondary arm. Reading it as the answer would pick the winner after seeing locked results. It cannot be
  claimed for study 1.
- **1b is a new study, not a re-reading of study 1's data.** New seeds, new primary arm, new criteria. The primary arm's design was
  informed by study 1's locked results; that is why none of study 1's seeds (1-15, 101-115) may count towards 1b's verdict.
- The question 1b answers: *if the reference check screens for sensor faults only, can levels alone detect pump wear to the study 1
  bars?* If yes, the open question for a plant is a checked reference, not the demand band. If no, the demand band was not the sole cause.

## 2. The single change under test

**The only change: the run check used to admit runs into the reference window.** Everything else is frozen exactly as in the
2026-11-06 amendment: front end and kink flow (2026-11-01 amendment), attribution (2026-11-02), reference window days 1-14 extended
day by day to 21, at least 8 accepted runs, Q_ref fit (shared slope), alarm = median of the pump's last **N = 5** deficits over
**T = 5 %**. No parameter is tuned for 1b, on any seed.

### 2.1 The original reason for a check
Skylink's frozen reference missed 5 of 23 dev runs because sensor faults fell inside the reference window and biased it. The check
exists so a faulty week cannot become "healthy". That purpose is about **sensor faults**. The demand band was added for a different
reason: it protected the whole-run flow formula from demand moving during a run. That formula was replaced by the kink estimate
(amendment 2026-11-01), which barely needs that protection (median error 1.1 % on dev seeds), yet the band stayed as written.

### 2.2 The light check, fixed now (constants are the code's current values; none is a new tunable)
A run is **accepted for the reference** (arm "b-light") only if all three hold:
1. **Level sanity** (`level`): no sample from 30 min before the start to 30 min after the stop fails the level rule of section 2,
   step 5: out of range, impossible rate of change, flat line of 30 min or more while the level should move, or a gap. (`CHECK_MARGIN`
   = 30 min, `FLAT_MIN` = 30 min.)
2. **Two-tank confirmation** (`unconfirmed`): the run's start and stop are confirmed by the opposite change in the other tank (step 1).
3. **Flow cross-check** (`cross`): reservoir-derived and source-derived flow differ by less than **15 %** of their mean
   (`CROSS_CHECK` = 0.15). A sensor step or drift shows up here.

**Dropped:** the **demand band** (demand before and after the run within 30 %) and the **length range** (0.5-2x median run length).
Both are operating checks, not sensor-fault screens. The length check rejected only 23 of 9660 runs on dev seeds, so dropping it is
immaterial; it is dropped so that the light check is describable as "sensor faults only".
"No fault flags" means exactly the three tests above, computed from the logged levels only. Truth fault logs are never read by the analysis.

### 2.3 Arms in 1b
| Arm | Reference check in the window | Role |
|---|---|---|
| **b-light** | the light check above | **primary** |
| b | the full study 1 check, incl. demand band and length range | reference arm, comparison only |
| b-unchecked | none | reference arm, comparison only |

Arms (a) and (c) are not re-run: they are not part of this question. The healthy-twin rule holds: every degraded run has a twin,
and the arm that scores a degraded run scores its twin.

### 2.4 What can be read now, without running anything (dev seeds 1-5, existing output)
- Study 1's front-end output on dev seeds counts, across the 9660 detected runs, per failed check (a run can fail several):
  demand 7303, level 764, unconfirmed 403, cross 264, length 23; 2213 accepted. The three light-check tests together fail **at
  most 764 + 403 + 264 = 1431 runs (14.8 %)**, so the light check admits **at least 85 %** of runs, against 22.9 % today. This is a bound,
  not a measure: how many of those runs are in the reference window, and with what flows, is not known until the check is built.
- The same output gave 100 % of pumps with 8 accepted runs by day 14 and 21 when the demand check is ignored (journal 2026-11-01,
  counted with true pumps). With attributed labels, (b-unchecked) had a reference for every pump at day 14.
- Not readable now: per-run joint pass counts for the light check, and its detection on any seed. Deliberately not computed: that
  would mean running the new arm on dev seeds before the criteria are approved.

## 3. Seeds, scenarios and the locked-run rule

- **Spent, never reused:** dev seeds 1-5 (tuned on), locked seeds 101-115 (study 1's verdict); seeds 6-15 are also kept out, to stay clear of study 1's range. Seeds 16-20, 26-100 and 116-200 are left unused.
- **New dev seeds 21-25.** For a smoke test of the new check (it runs, tests pass, the pipeline works) and for the "dev evidence"
  predictions below. **No tuning on them:** no constant of section 2.2 or the frozen arm settings may be changed because of what they show.
  If they show a bug, the fix is a code fix with a test and a journal entry, not a parameter change. If a constant would need to
  change, the study stops and the owner decides on an amendment.
- **New locked seeds 201-230 (30 seeds).** Not run, not read and not used for any purpose before the verdict step. Conditions as in
  study 1: six degraded conditions per seed, each with its twin: 180 degraded runs, 180 twins. Per D level: 60 degraded runs.
- **The single locked-run rule (as in study 1):** every locked seed is run once with the arms frozen; no tuning on locked seeds, no
  re-running a locked seed for a better number. A failed run (crash, void scenario handled by the simulator's redraw rule) may be
  re-run only if it produced no scored output, and that is logged. Every locked-seed run is logged in `JOURNAL.md` with commit,
  queue and time. Compute on the night host only.
- The verdict script is built and smoke-tested on dev seeds 21-25 before the locked run, as for study 1.

## 4. Metrics
As study 1, section 3 (M1-M6), scored from the end of each pump's reference window to day 63, Wilson 95 % intervals, pass rules on
point estimates. Added: **M7 pumps with a reference**: the share of pumps (both pumps, all 360 scenarios) that have a reference
by day 21, per arm. It is reported, not a pass rule; it is the mechanism claim.

## 5. Criteria, pass rule, kill rule and outcomes

### 5.1 C1b: wear detected from levels alone with the light check (primary, locked seeds 201-230, arm b-light)
The same bars as study 1's C1:
- D = 20 %: detection >= **90 %** (54 of 60), median delay <= **7 days**;
- D = 10 %: detection >= **70 %** (42 of 60), median delay <= **14 days**;
- false alarms <= **0.5 per pump-month**, pooled over all scored pump time;
- of the detections, >= **90 %** name the right pump.
D = 5 % is reported as the smallest-loss probe, no pass rule.

### 5.2 C5: was the demand check the cause? (diagnostic, reported next to the verdict, uses arms b, b-light, b-unchecked)
- **Supported** if b-light meets C1b's detection bars **and** exceeds arm (b) (full check, same seeds) by >= **20 percentage points**
  at D = 20 %.
- **Falsified** if either holds:
  1. b-light is under C1b's detection bar at D = 20 % **and** b-unchecked is at or over it. The method works with no check, so what
     starves or poisons b-light lies in the parts kept (level sanity, confirmation, cross-check), or in the fact that anything
     checked is a smaller sample. The demand band was not the sole cause.
  2. b-light is within **10 points** of arm (b) at D = 20 %. Dropping the demand band changed little.
- Otherwise reported as **inconclusive** with the three arms' numbers and M7.

### 5.3 C6: the check earns its place (as study 1's C3, same wording)
On scenarios with a forced reference-window fault, b-light has at most **half** the M6 count of b-unchecked, or both are zero
(then "not tested"). Reported as its own finding. Not part of the verdict.

### 5.4 C4b: front end sound
Soft targets as study 1's C4: M1 >= 98 %, M2 <= 3 %, M3 >= 95 %. Reported. Not part of the verdict.

### 5.5 Kill rule
Study 1b's primary arm is **killed** (the light check is declared not worth pursuing in this form) if, on the locked seeds, either:
- b-light's false alarms exceed **0.5 per pump-month**, or its right-pump rate is under **90 %**, whatever its detection: the light
  check lets faulty references in; or
- b-light detects less than **50 %** at D = 20 %.
Both are reported as "check was needed" or "light check failed", plainly. A killed arm is a result.

### 5.6 Verdict wording (fixed in advance)
- **"Yes with a light check: tank levels alone detect pump wear when the reference check screens sensor faults only"** = C1b passes.
  This does **not** overturn study 1's verdict, which stays "not shown, as registered". It says what the second study found.
- **"No"** = every arm (b-light, b, b-unchecked) detects < **50 %** at D = 20 %.
- Otherwise **"not shown"**, with the measured numbers and the part of C1b that failed.
- C5 (cause) and C6 (check earns its place) are reported next to the verdict, each as supported / falsified / inconclusive.

## 6. Predictions (written before any run; direction matters more than size)

Prediction basis: study 1's locked and dev numbers, and the bound in section 2.4. Ranges are my 80 % ranges.

| # | Prediction |
|---|---|
| P1 | M7: b-light gives a reference to **at least 95 %** of pumps (b: about 55 %; b-unchecked: about 100 %). |
| P2 | b-light detection at D = 20 %: **93 %** (range 85-100); at D = 10 %: **90 %** (range 78-98); at D = 5 %: **55 %** (range 40-70). |
| P3 | Median delay: D = 20 %: **3-5 days**; D = 10 %: **5-9 days** (study 1 dev, unchecked: 2.7/6.7 and 3.6/8.9). |
| P4 | False alarms: **0.03 per pump-month** (range 0.01-0.15). Right pump **>= 98 %**. |
| P5 | Arm (b) on the new seeds repeats study 1: **55-70 %** at D = 20 %, **40-55 %** at D = 10 %. b-unchecked repeats: **95-100 %** at both. |
| P6 | C1b passes: probability about **70 %**. The likeliest failure is D = 10 % at 60-70 % detection from a few poisoned references, not a collapse. |
| P7 | C5 supported: about **65 %**; falsified by clause 1 (the kept checks starve or poison): about **15 %**; clause 2 or inconclusive: about 20 %. |
| P8 | C6: b-light's M6 is **similar** to b-unchecked's (at most 1.5 times less), so C6 does **not** pass cleanly (probability of passing about 35 %). Expected M6 over 30 seeds: b about 55, b-unchecked about 28, b-light 25-40. |

**The risk that the light check lets faulty references in, and false alarms rise.** The kept tests catch spikes, stuck, dropout
and the flat/gap/rate faults. They do not clearly catch a **permanent step** (5-20 cm) or a slow **drift** (0.5 cm/h), which the
simulator draws. A drift of 0.5 cm/h moves a 200 m² tank's apparent flow by about 1 m³/h of about 200, which is below the 5 %
alarm threshold, and a level step barely moves a kink-based flow, so I expect small bias; but a step that lands inside the
reference window changes lift (h_r - h_s) by up to 0.2 m and could bias Q_ref(lift) if the lift slope is steep. The cross-check should
catch the worse cases. If I am wrong, it shows as false alarms above 0.15 per pump-month (P4) and a higher M6 for b-light; the kill rule
(section 5.5) is the backstop. Also: without the demand band the reference includes runs during bursts and demand ramps; the kink method
was 1.9 % off on burst runs on dev seeds, which is inside the threshold, but the median of 8 runs in the window is not immune to a
bad week. Probability that b-light's false alarms are above 0.15 per pump-month: about **15 %**; above 0.5: about **3 %**.

## 7. Sample size and interval reasoning

- 30 seeds give **60 degraded runs per D level**, double study 1's 30. Wilson 95 % interval for 54 of 60 (90 %): **0.80-0.95**
  (study 1's 27 of 30 would have been 0.74-0.97). For 42 of 60 (70 %): about 0.58-0.80.
- Power against the bars, exact binomial, if runs were independent: true rate 93 % passes the 90 % bar (>= 54 of 60) with probability
  **0.88**; true 90 %: **0.61**; true 85 %: **0.18**. A true 80 % passes the D = 10 % bar (>= 42 of 60) with probability **0.98**, true 70 %: **0.56**.
  So a method that really detects 93 % is likely to pass, and one at 85 % is likely to fail; a true 90 % is a coin flip, which is the
  bar's nature, not the sample's.
- Runs are **not independent**: the six conditions of a seed share the plant, demand and nuisance draws, and each degraded run shares its first weeks
  with its twin, so 60 runs are fewer than 60 independent ones, closer to 30 seeds for anything driven by the plant. The intervals are therefore a little
  optimistic; reported anyway, and the per-seed pattern is shown next to them.
- Study 1's 15 seeds and 1b's 30 are not pooled for a verdict. Any pooled number is labelled "descriptive".
- 30 seeds were chosen to tighten the interval, at a cost of about 8 minutes of night-host compute (study 1: about 4 minutes for 15 seeds, three arms). No more seeds are reserved.

## 8. Amendment rules and design choices that bind 1b

- Changes after approval go only in the *Amendments* section of this file, dated, with a reason, naming what is not changed. Thresholds, the pass rule, the kill rule, verdict wording, predictions and the locked seed list are never edited in place.
- Amendments before the locked run are allowed only for bugs found on dev seeds 21-25 (code), never for a constant or a bar. Any amendment after the locked run is a note, not a change of verdict.
- The simulator owns event time and the truth log; the analysis never imports from the simulator. Compute on the night host only. Offline.
- No model arms. No richer signals (pump states, current, flow meters). Those are later studies.
- The predictions in section 6 stay as written, even if they turn out wrong; the report places them next to the result.

## 9. Open questions for the owner (at most three; each with my recommended default)

1. **Keep the flow cross-check and the two-tank confirmation in the light check, or use level sanity only?**
   *Default: keep all three.* They are consistency checks on the sensors, not on demand; level sanity alone would not catch a stepped sensor.
   Level-sanity-only is a cleaner "sensor faults only" story but a bigger poisoning risk (P7 clause 1 more likely).
2. **Is 30 seeds right, and is the "Yes with a light check" wording acceptable?**
   *Default: yes to both.* 30 seeds (about 0.8-0.95 at 90 %) is enough to separate the plausible outcomes; the wording says what 1b found without overturning study 1.
3. **Should 1b also try a relaxed demand band (for example 60 %) as a fourth arm?**
   *Default: no.* One change at a time. If b-light fails and b-unchecked passes, a relaxed band is a candidate for a study 1c.

## What happens on approval
1. This file is merged into main in its own commit (`Approved-by: Martin: "<words>"`), unmerged branch `study-1b` until then.
2. A Sonnet session builds the light check in `wpc.frontend`/`wpc.reference` and a b-light arm in `wpc.armscore`, with tests (planted sensor-fault
   cases must be rejected; planted demand-burst runs must be accepted), and extends `wpc.verdict` for C1b, C5, C6; tests green, no run.
3. A smoke run on dev seeds 21-25 on the night host, logged in `JOURNAL.md`; bugs fixed by code only.
4. One locked run of seeds 201-230 on the night host, logged; `reports/verdict-study1b.md` written from it; the README states both studies' answers side by side.
No push; no remote.

## Amendments
- 2026-11-14: approved by the owner. Open questions 1-3 take their recommended defaults (keep all three sensor checks; 30 seeds and the wording "Yes, with a light check"; no fourth arm with a relaxed demand band). No threshold, bar, seed or prediction changed.
