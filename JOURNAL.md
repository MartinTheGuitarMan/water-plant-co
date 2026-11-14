# Journal

## 2026-10-25: repo built
**Why.** The owner: the next experiment after Skylink Station, generic and clean-room, starting from tank levels only.
**Done.** Scaffold, README with the plant and the question, rules (`CLAUDE.md`), first design notes. No criteria, code or numbers.
**Decision.** Experiment not started; the pre-registration is the first step when it starts.

## 2026-10-25: the company (story only)
**Why.** The owner: run it as a fictional utility, "Water Plant Co", and think of a fleet. **Done.** README story and roles, fleet as
the last backlog arm and design note. **Decision.** One plant first; still not started.

## 2026-10-25: renamed to Water Plant Co
**Why.** The owner: the company is the experiment; virtual pump sensors are its first method. **Done.** Repo, package (`wpc`) and
texts renamed. **Decision.** Still not started.

## 2026-10-25: the loop is switched on
**Owner.** "Go": a scheduled daily pass at 09:00 on the day host; compute on the night host in daytime; the night-host checkout and
one uv package install there are approved. **Next pass.** Write the pre-registration only, commit it, stop.

## 2026-10-29: pre-registration for study 1 (Pass 1 of 21)
**Why.** The loop's first step: criteria before code. No journal entry from 2026-10-26 to 10-28, so this is the first pass that ran.
**Result.** `docs/success-criteria.md` committed on its own (7da494b): plant (two tanks, two alternating pumps with hidden swaps,
pump and system curves), wear as flow loss at equal head (5/10/20 %, 3- or 14-day ramp, one pump), demand, leaks and demand growth
as nuisances, level-sensor faults (half the scenarios get one in the reference window); arms (a) online-adaptive, (b) frozen checked
reference per pump, (b-unchecked), (c) pump vs pump; metrics M1-M6; criteria C1-C4; fixed verdict wording; hypotheses H1-H8.
Dev seeds 1-5, locked seeds 101-115 (not run).
**Read honestly.** The pass rules are guesses at what an operator would accept, not derived from anything; they now bind. Arm
parameters stay tunable on dev seeds until a freeze amendment, which also names the primary arm.
**Decision.** Stop here as the loop says. Next pass: night-host plumbing.

Pass 2026-10-29: no finding (pre-registration only). Open ideas: 4

## 2026-10-29: night fallback added to the plumbing requirements
**Why.** Skylink's night host idled three nights (10-26 to 10-28) because no pass ran. The owner accepts that the day host is often off.
**Done.** Backlog item 2 and `docs/design.md` now require a default queue (dev seeds only, commit recorded, empty until the simulator
exists) and missed-pass notes by the next pass. Docs only; nothing built, night host untouched.
**Decision.** Build it with the plumbing.


## 2026-10-30: night-host plumbing (Pass 2 of 21)
**Why.** First open backlog item; nothing can run on the night host without it.
**Result.** `wpc.night` works through `config/queue.txt`, then `config/default-queue.txt`: 07:00-22:00, 30 minutes of compute a day
(counted across starts), refuses while a Skylink job runs, logs every start in `runs/night-log.tsv` with its commit. A locked seed is
an error in the default queue, and in the queue unless `--allow-locked` is given (verdict step only). `wpc.missed` compares journal
pass dates with the log. `scripts/night-sync.sh` does setup, status, push, run, pull. 28 tests green on the day host. Checkout created on
the night host (95 MB, packages installed with uv, as approved); smoke run logged "nothing queued, fallback empty" at b523d8f.
Skylink's checkout was not touched. Free disk on the night host: 13 GB.
**Read honestly.** The tests prove the rules with a fake clock and fake Skylink check; on the night host only the idle path has run,
so the real pgrep guard, a real cut and the budget have not been seen live. **The fallback is not automatic yet**: nothing on the night
host starts the runner, because a timer there is outside the approval (checkout and packages only). Until the owner says yes, a
missed pass still means an idle day, which is what the requirement was meant to stop. Skylink's own `busy` pattern over ssh may match
its own shell line (no brackets); not checked and not touched, noted for its owner.
**Decision.** Item done apart from the timer, which goes to the owner. Not built around. Next pass: simulator.

Pass 2026-10-30: finding: the fallback cannot start itself without a timer on the night host, which needs the owner's yes. Open ideas: 3


## 2026-10-31: simulator (Pass 3 of 21)
**Why.** First open backlog item; the analysis needs level logs and truth to score against.
**Result.** `wpc.sim` builds section 1 of the pre-registration: `levels.npz` holds only the two logged series and the two areas,
`truth.json` the rest. 56 tests green on the day host. Dev seeds 1-5 ran on the night host at 72ca6ea through the real runner (mode
fallback, 34 s logged in all, nice'd, inside the window): 60 scenarios, no voids, water balance error at most 2.5e-13, swap share
5.03 %, 175-244 runs per scenario, median run 3.1 h, longest 8.0 h, reservoir 2.99-4.50 m, source 1.46-4.72 m. No locked seed used.
Flow loss at the operating point, mean at the end of each degraded run: D 5 % gives 3.6 %, D 10 % gives 7.2 %, D 20 % gives 15.3 %.
**Read honestly.** The real signal is about three quarters of D, so the 5 % probe is only 3.6 %, close to the 3 % flow-error target
(C4): H4's "5 % detected in < 50 %" looks likely, but that is a read of the arithmetic, not a measurement. The source tank swings
up to 3 m, which moves the lift by more than the 5 % signal, so the lift correction is essential, not a refinement. The share of
scenarios with a forced fault came out at 20 of 30 on the dev seeds (p = 0.5); chance, but the dev set has more of them than the
locked set should. These numbers check that the simulator behaves; they say nothing yet about detection. The runner has now done
real work on the night host, but the Skylink refusal and a budget cut are still unseen live.
Choices the pre-registration left open (no threshold touched, nothing the analysis sees): each condition has its own draws rather
than sharing a plant across a seed; treatment inflow base = mean demand, gain 80 m³/h per m, limit 250 m³/h, rate 60 m³/h per hour;
the daily shape's knots and a midday dip of 0.54 that gives a weekday mean of 1 (a weekend day comes out about 1 % higher); the
forced fault goes on a random sensor with a random kind; a drift's offset clears when it ends; duty alternates by start count, so a
swap does not shift it; a dry reservoir also voids a scenario. Section 0 mentions runs with both pumps, section 1.1 has one at a
time, so `both_pumps` is always false.
**Decision.** Item done. Next pass: level-only analysis on the dev seeds, front end first (run detection and per-run flow).

Pass 2026-10-31: finding: flow loss at the operating point is about three quarters of D (3.6 / 7.2 / 15.3 %), so the 5 % probe sits near the flow-error target. Open ideas: 2


## 2026-11-01: front end, run detection and per-run flow (Pass 4 of 21)
**Why.** First open backlog item, front end first.
**Result.** `wpc.frontend` cleans the levels, finds kinks in both tanks, pairs them into runs and gives flow, lift and the run checks.
`wpc.score` compares with truth; both are in the default queue. 71 tests green on the day host. Dev seeds 1-5 ran on the night host
at dffa143 and 22f8c2d (real runner, mode fallback, 151 s today, inside the window); no locked seed used. From day 14, 60 scenarios:
M1 precision 100 %, recall 99.98 % (9660 of 9662), and every run clear of faults found (8384 of 8384). M2 on accepted runs at
a 45 min fit: `q_kink` median 1.1 %, 90th percentile 2.7 %, bias 0.0 %, 1.9 % on runs with a burst; `q_source` alone 1.1 %,
`q_reservoir` alone 1.7 %; the pre-registered `q_whole` 11.1 %, bias -9.7 %. Run checks: 22.9 % accepted; failures were demand 7303,
level 764, unconfirmed 403, cross 264, length 23 (a run can fail several).
**Finding that matters.** The 30 % demand check (section 2, step 5) rejects 76 % of the runs. Counted with true pumps, so an upper
bound before attribution, only 10 % of pumps have 8 accepted runs by day 14 and 57 % by day 21, the last day allowed; with the demand
check ignored it is 100 % on both days. A pump without a reference counts every later miss, so as written about 43 % of pumps
are out of arms (b) and likely (c), and C1 at D = 20 % (90 %) looks out of reach for a reason unrelated to the study's question.
The check protected the whole-run formula from demand moving during a run; the kink estimate barely needs that protection.
**Read honestly.** The strong M1 and M2 are on a simulator whose demand is smooth by construction (cosine knots, 1 h noise), and the
kink method benefits directly from that; a real plant could be less kind. M2 covers accepted runs only, so it says nothing about the
rejected 77 %. Twins share their first weeks, so 60 scenarios are about 30 independent ones. The window was chosen on these same seeds
(1.4 % at 30 min, 1.1 % at 45, 1.2 % at 60). The selection explanation is measured, not assumed: interpolated demand sits 8.1 % of the
flow below true demand, out of the -9.7 % bias; the remaining 1.6 % is not explained. The 43 % is a count of runs, not a measured
detection rate; no arm exists yet. Sensor step faults are only spliced when both sides are in the log. H2 holds for `q_kink` but its
second half does not: burst runs are not clearly the worst. H1's "stuck and dropout cause most misses" cannot be judged from 2 misses.
**Process slip.** dffa143 was committed with one test failing (the default-queue test, out of date after an intended change), because
my command did not stop on the failure. Fixed in fbcf646, which was not on the night host for the first run; the failing test touched
no running code, and 22f8c2d includes the fix. Later commits were gated on a green run.
**Decision.** Amendment committed: Q̂ from the kinks (allowed, no threshold touched). The 30 % check is a pre-registered number, so it
stays as written and goes to the owner; not relabelled or worked around. Next pass: pump attribution, then the reference.

Pass 2026-11-01: finding: the pre-registered 30 % demand check leaves about 43 % of pumps without a reference by day 21, and the whole-run flow formula is 11 % off for a selection reason; kink flow is 1.1 %. Open ideas: 2


## 2026-11-02: pump attribution, M3 (Pass 5 of 21)
TLDR: Built pump attribution from flow and turn order, because the per-pump reference needs it; M3 is 94.0 %, just under the 95 % target.
**Why.** First open backlog item. No answer from the owner on the 30 % demand check, so it stands as written.
**Result.** `wpc.attribute`: alternation, a hidden swap called when a run's lift-corrected flow fits the other pump's last 6 runs, and
causal labels. 79 tests green on the day host at 3c1e729. Dev seeds 1-5 on the night host (real runner, mode fallback, 383 s today over
four commits, inside the window); no locked seed used. M1 and M2 unchanged. M3 from day 14: **94.0 %** (9101 of 9680), days 1-14:
94.2 % (2626 of 2788), target 95 % (C4). Errors: 371 hidden swaps, 164 other, 44 on worn runs. 112 of 483 hidden swaps found (23 %).
44 of 60 scenarios have pumps within 2 %: mean M3 95.5 %, against 90.8 % for the 16 others.
**Read honestly.** Plain alternation would score about 95 % with no lost step, so the correction has not shown it adds anything
overall, though I did not run alternation alone and that figure is arithmetic. H3's "nearly all errors are hidden swaps" fails: 64 % are. The
wider pairs' 90.8 % is partly the one lost run below (it falls in a 2.4 % pair) and false swaps are not separated from it. Both
M3 numbers come from scenarios that share a seed and early weeks. What M3 costs the arms is unknown until they exist.
**Lost run.** One true run (seed 1, day 42, in two scenarios) is missed and the turns stay shifted after it: 57 % M3 in those two.
It is the largest single error. No repair is in the code. Tried and dropped: a reservoir climb between runs (never fired, largest
climb 3 cm, cause of the hiding not established); flip rules (four mismatches: 93.0 %, worst 39.6 %; summed evidence: 89.8 %), which fire on
healthy or worn scenarios. The first flip rule passed its hand-made test and failed on the dev seeds. These comparisons are not one
change at a time: the 93.0 % version also kept called swaps in the history, and the 89.8 % version was the commit with the failing test.
**Process slip, second time.** 9e76bcc was committed and sent to the night host with one test failing (which one was not read before moving on), because `pytest | tail` hides the
exit code. Same cause as pass 4; that entry's "later commits were gated" did not fix the method. 9e76bcc ran on dev seeds only and its
numbers are the 89.8 % above. Fixed in 3c1e729; gating now reads pytest's exit code, and `docs/daily-loop.md` says so.
**Decision.** Item done with M3 under the soft target; no verdict depends on C4 alone. Amendment committed for the recent-run signature.
Next pass: the frozen checked reference, then arm (b). That will show what the demand check and M3 actually cost.

Pass 2026-11-02: finding: attribution reaches 94.0 %, and one lost run shifts the labels for the rest of a scenario with no safe repair yet. Open ideas: 2


## 2026-11-03: arm (b), frozen checked reference, scored on dev seeds (Pass 6 of 21)
TLDR: Built arm (b) and its unchecked twin and scored them on dev seeds, because the arms answer the study's question; the 30 % demand check as written cuts arm (b) detection to under half.
**Why.** First open backlog item: the frozen checked reference, then arm (b). No answer from the owner on the 30 % demand check, so it stands as written.
**Result.** `wpc.reference`: per pump (attributed labels), accepted runs in days 1-14, extended day by day to day 21 until 8; Q_ref = q0 +
slope × lift, the slope shared by both pumps; deficit 1 − Q̂/Q_ref on usable runs after the window; an alarm episode while the median of
the pump's last N deficits is over T. (b-unchecked) takes every run with a flow and a lift in the window. `wpc.armscore` scores M4, M5 and
M6 over T ∈ {3, 4, 5, 6 %} × N ∈ {3, 5, 9}. 88 tests green on the day host at 9653251. Dev seeds 1-5 on the night host (real runner, mode
fallback, about 100 s today, inside the window; the pool also ran there); no locked seed used. 30 degraded runs, 5 per condition.
At T = 5 %, N = 5: arm (b) has a reference for 53 % of pumps; detection 2/5 at D 20 % fast, 1/5 at D 20 % slow, 2/5 and 4/5 at D 10 %;
false alarms 0.06 per pump-month; 13 of 30 detected, and 15 of the 17 misses are a worn pump with no reference. (b-unchecked), same
setting: every pump has a reference at day 14; detection 5/5 in all four D ≥ 10 % conditions, median delay 2.7 and 6.7 days at D 20 %,
3.6 and 8.9 at D 10 %; false alarms 0.09 per pump-month; right pump 100 %. M6 (b) 16 against (b-unchecked) 17 at that setting.
**Read honestly.** The 30 % demand check, not the method, decides arm (b): its misses are almost all pumps it never gave a reference,
which the 2026-11-01 count predicted (43 % without one). With the check off in the window, the same deficit and alarm meet C1's numbers
on dev seeds, but 5 runs per condition give Wilson intervals of about 0.57-1 for 5/5, the grid was chosen and read on the same seeds, and
twins share their first weeks. C3 as worded counts misses, so a check that withholds references scores worse than no check (16 vs 17
here, 65 vs 79 at 3 %/3): it cannot pass while the demand check removes half the references. Runs that failed only the demand check still
count after the window (arm choice). Label mapping to true pumps uses truth, in the scorer only. Arms (a) and (c) do not exist yet.
**Decision.** Item done for (b). No threshold touched; the demand check stands until the owner answers, and is now the main question.
Next pass: arm (c), then arm (a), then the freeze amendment (primary arm and alarm settings) on dev seeds.

Pass 2026-11-03: finding: as pre-registered, arm (b) detects 13 of 30 dev wear runs because the 30 % demand check leaves 47 % of pumps without a reference; without the check in the window it detects every D ≥ 10 % run at 0.09 false alarms per pump-month. Open ideas: 2


## 2026-11-04: arm (c), pump vs pump, scored on dev seeds (Pass 7 of 21)
TLDR: Built arm (c) and scored it on dev seeds, because it is the next open arm; it has almost no false alarms but detects fewer wear runs than arm (b), as the demand check still starves it of references.
**Why.** First open backlog item: arm (c), then arm (a), then the freeze amendment. No missed passes. No answer from the owner on the 30 % demand check, so it stands.
**Result.** `reference.relative_alarms`: the median of each pump's last N lift-corrected deficits against the other pump's; the alarm names the pump
whose deficit is over the other's by more than T. Read only when both pumps have equally many runs after their windows (the first version raised a
one-run false alarm when a shift hit the pump that runs first; the test caught it). Same checked reference as arm (b). 89 tests green on the day host at e14c705.
Dev seeds 1-5 on the night host, fallback queue, about 20 s, daytime; no locked seed used. At T = 5 %, N = 5: (c) detects 8/30 (b: 13/30),
0.01 false alarms per pump-month (b: 0.06), 0 false alarms in scenarios with a leak or growth (b: 2), right pump 100 %, M6 14 (b: 16). At T = 3 %, N = 5:
(c) 10/30, 0.17 per pump-month, 1 with leak or growth; (b) 15/30, 0.56, 22.
**Read honestly.** The difference between pumps cancels what hits both (leak, growth), which is why (c) is quiet; the same cancelling costs it
detection, since it only fires when the worn pump is also checked against a healthy one with a reference. Both pumps need a reference, so (c) inherits the demand-check
problem twice (53 % per pump, so fewer pairs). H5 (fewer false alarms, similar detection) holds for false alarms and fails for detection on these 5 seeds.
Per-condition counts are 5 runs; the grid is read on the seeds it was chosen on. (c) was run only with the checked reference; (c) on the unchecked reference is not run.
**Decision.** Item done. No threshold touched. Next pass: arm (a), then the freeze amendment (primary arm and settings) on dev seeds. Whether (c) should use a reference built without the demand check is part of that amendment's question.

Pass 2026-11-04: finding: arm (c) is nearly silent on healthy and leak/growth scenarios (0.01 false alarms per pump-month) but detects 8 of 30 dev wear runs against arm (b)'s 13. Open ideas: 2


## 2026-11-05: arm (a), online-adaptive fill time, scored on dev seeds (Pass 8 of 21)
TLDR: Built arm (a) and scored it on dev seeds, because it is the next open arm; fill time follows demand, so the arm either alarms all the time or sees wear no better than noise.
**Why.** First open backlog item: arm (a), then the freeze amendment. No missed passes. No answer from the owner on the 30 % demand check, so it stands.
**Result.** `wpc.adaptive`: per two-tank-confirmed run, fill time (stop minus start) over an EWMA baseline taken before the run (alpha 0.03 or 0.1);
alarm when the median of the latest N deviations is over T; plant-level, no attribution, no checks, scored from day 14 over 2 pumps' time.
`armscore.judge_plant` scores it (any alarm after onset detects). 93 tests green on the day host. Dev seeds 1-5 on the night host (fallback queue, about 5 s a seed,
daytime, twice: the grid was widened after the first look); no locked seed used. At alpha 0.1, N = 9: T = 15 %: 1.73 false alarms per pump-month, detection 5/5 in every condition;
T = 25 %: 0.19 false per pump-month, 36 false alarms in leak or growth scenarios, detection 0.4-0.8 per condition, D 5 % about as often as D 20 %, median delays 4-31 days;
T = 40 %: 0.00 false, detection 0 (N = 9) or 0.2-0.4 (N = 5).
**Read honestly.** Fill time moves with demand, so no setting gives low false alarms and wear detection together: where it detects, it detects D 5 % as well as D 20 %, so it is
reacting to demand and leaks, not to wear. H6's two parts (< 40 % of slow 10 % ramps, > 1 false alarm per pump-month with leak or growth) are met at different settings, never at the
same one, so H6 is not cleanly shown either way on these seeds; it was designed as a trap and the trap is real, but a plant-level "any alarm after onset" rule flatters it when it
alarms constantly. For C2 the fair comparison is a setting with false alarms near the primary arm's (about 0.2 per pump-month): arm (a) 0.4-0.8 detection against arm (b-unchecked)
5/5, so the 20-point gap holds on dev seeds; with arm (b) as written (the demand check) the gap does not. 5 runs per condition, grid read on the seeds it was chosen on.
**Decision.** Item done. No threshold touched. Next pass: the freeze amendment (primary arm, alarm settings, and the demand-check question for (b) and (c)) on dev seeds.

Pass 2026-11-05: finding: arm (a) cannot separate wear from demand: its alarms are either constant (>1.7 false per pump-month) or, at 25 %, weakly tied to wear size (D 5 % detected about as often as D 20 %). Open ideas: 1


## 2026-11-06: freeze amendment (Pass 9 of 21)
TLDR: Froze the arm settings and named arm (b) primary on dev-seed numbers, because the verdict step needs fixed settings before any locked seed; no pass rule changed.
**Why.** First open backlog item: the freeze amendment. No missed passes. No answer from the owner on the 30 % demand check, so it stands as written.
**Result.** Amendment 2026-11-06 in `docs/success-criteria.md` (commit 01ca5de): primary (b), T = 5 %, N = 5; (c) T 5 %, N 5; (a) alpha 0.1, N 9, T 25 %; (b-unchecked) same as (b). Read from the existing dev pool; no new run, no code, no locked seed.
**Read honestly.** With the demand check as written, (b) detects 13/30 on dev seeds; C1's D = 20 % bar of 90 % is out of reach, so "not shown" is the likely verdict. This is stated in the amendment in advance. The settings were read on the seeds they were chosen on.
**Decision.** Item done. Next pass: the verdict step (locked seeds once, `reports/verdict-study1.md`, README answer), unless the owner answers the demand-check question first, which needs its own amendment before.

Pass 2026-11-06: finding: freeze set; arm (b) primary at 5 %/5, expected to end "not shown" unless the demand check changes. Open ideas: 1


## 2026-11-07: verdict on the locked seeds (Pass 10 of 21)
TLDR: Ran the pre-registered pass rule once on locked seeds 101-115 and wrote the verdict, because the arms were frozen on 2026-11-06; the answer is "not shown".
**Why.** First open backlog item: the verdict. No missed passes. No answer from the owner on the 30 % demand check, so it stood as written and no amendment was made.
**LOCKED RUN LOG.** 2026-11-07 09:09 on the night host, commit c25287a, queue `lock-sim-101..115`, `lock-fe-101..115`, `lock-arms-101..115`, all 45 items ok, about 4 minutes of compute, daytime, no Skylink job. Each locked seed was run once; nothing re-run, nothing tuned. Code: `wpc.verdict` (commit 64978c0, tested on hand-made rows and smoke-run on dev seeds before the locked run).
**Result.** `reports/verdict-study1.md`. Primary arm (b), 5 %/5: D 20 % detection 19/30 = 63 % (bar 90 %), median delay 2.7 d (bar 7); D 10 % 14/30 = 47 % (bar 70 %), 8.0 d (bar 14); false alarms 0.01 per pump-month (bar 0.5), right pump 100 % (bar 90 %). C1 fails on both detection rates: verdict "not shown" (not "no": other arms exceed 50 % at D 20 %).
C2 fails: slow ramps D >= 10 %, (b) beats (a) by 17 points (bar 20). C3 fails: M6 27 for (b) against 14 for (b-unchecked). C4: M1 100 %/100 %, M2 1.1 %, M3 95 % (target 98 % for M1 met; M3 target 95 % met).
Secondary arms: (b-unchecked) 100 % at D 20 % and D 10 %, 60 % at 5 %, 0.02 false per pump-month; (c) 27 % and 23 %; (a) 43 % and 37 %, 0.13 false.
**Read honestly.** The method works and the check is what fails: with the demand check as written the reference starves half the pumps, and every miss is a pump with no reference. Without the check the same method gets 100 % on 60 runs, which the dev seeds (5/5) predicted, now on seeds that were never tuned. C3 fails the other way round from its intent: the check withholds references, so it scores worse than no check. The verdict wording stays "not shown" because the pre-registered primary arm is (b) with the check. A follow-up study with the demand check relaxed or replaced would need its own pre-registration and the owner's go.
**Decision.** Verdict written, README states the answer. No threshold, rule or hypothesis changed. Next pass: confirm `no finding` to close the definition of done, then stop.

Pass 2026-11-07: finding: verdict "not shown" on locked seeds: arm (b) detects 63 % of 20 % wear and 47 % of 10 % wear (bars 90 and 70) because the 30 % demand check starves the reference; without the check, 100 %. Open ideas: 0



## 2026-11-14: study 1b pre-registration drafted (owner session, no pass)
TLDR: Drafted the pre-registration of follow-up study 1b (light reference check, new seeds), because the owner disliked study 1's ambiguous result and said to draft it; nothing is run and nothing is approved.
**Why.** Study 1's verdict is "not shown": the 30 % demand check starved half the pumps of a reference, while the unchecked arm found 100 %. The unchecked arm was not the registered primary, so it cannot be claimed; a new study with its own criteria and new seeds can test the light check.
**Result.** `docs/success-criteria-1b.md` on branch `study-1b` (not merged, no push): one change (the check keeps level sanity, two-tank confirmation and the 15 % flow cross-check; drops the 30 % demand band and the length range), arms b-light (primary), b and b-unchecked (reference), study 1's bars unchanged, kill rule, C5 for the causal claim, predictions with numbers, dev seeds 21-25, locked seeds 201-230 (30), one locked run.
**Read honestly.** The dev evidence is a bound from existing counts (the light check admits at least 85 % of runs; 764 + 403 + 264 failures of 9660), not a measure. The idea came from study 1's locked results, which is why none of its seeds may count. No simulation, scoring or seed was run or read; study 1's verdict is unchanged.
**Decision.** Waiting for the owner's approval and answers to the 3 open questions in section 9. Nothing built until then.


## 2026-11-14: study 1b built and smoke-run on dev seeds 21-25 (build session, no pass)
TLDR: Built the light reference check, the b_light arm and the study 1b verdict code, and smoke-ran them on dev seeds 21-25 only, because the approved criteria require code and a smoke before any locked seed; the smoke ran clean and no locked seed was touched.
**Why.** Study 1b was approved today ("Approve Water Plant Co"); its section "What happens on approval" asks for steps 2 and 3: build with tests, then a dev-seed smoke. Study 1's verdict ("not shown") is unchanged.
**Built (branch `build-1b`, four commits plus this one, no push).** `reference.in_reference(run, "light")` accepts a run if none of `level`, `unconfirmed`, `cross` failed (the demand band and length range are not read); `frontend.failed_checks` and every constant are untouched. `armscore.ARMS["b_light"]`, alarms as arm (b). `verdict.decide_1b` / `report_1b` / `--study 1b` (C1b, C5, C6, kill rule, M7; `--smoke` labels a dev report as not a verdict). `wpc.night` accepts dev 21-25 and locked 201-230 (locked still needs `--allow-locked`). 116 tests green.
**Tests.** Planted spike, stuck sensor, dropout and cross-check failures are rejected by the light check; planted demand bursts and a demand step inside a run are accepted (and rejected by the full check). Regression: (b), (b-unchecked), (c), (a) on dev seeds 1-5, all 240 arm cells, are byte-identical between unmodified main and this branch on one machine; against the stored night-host files they match except 8 b_unchecked cells whose fitted slope differs in the 14th digit (the night host's numeric library). That difference is identical on main, so it is not from this change; the stored-file test therefore compares floats to 1e-9.
**Smoke.** 2026-11-14 19:05 on the night host, branch build-1b at a69cb14, queue `dev-sim/fe/arms-21..25`, 15 items ok, about 5 s a seed for arms, daytime, no Skylink job; the night host's checkout is now on `build-1b`. Dev seeds 21-25, 10 degraded runs per D level: b_light 10/10 at D 20 % (4.7 d), 10/10 at D 10 % (6.3 d), 4/10 at D 5 %, 0.01 false alarms per pump-month, right pump 100 %, reference for 100 % of pumps (M7); b 4/10, 7/10, 3/10, M7 53 %; b_unchecked 10/10, 10/10, 5/10, M7 100 %. M6: 2, 3, 2 over 18 forced-fault scenarios.
**Read honestly.** Predictions: P1 hit (100 % against 95 %); P2 hit at D 20 and 10, D 5 % at 40 % is at the bottom of its range (n = 10); P3 hit; P4 hit; P5 missed for b (40 % at D 20, below 55-70; 70 % at D 10, above 40-55), with 10 runs per level the intervals are wide; P8's direction holds (b_light's M6 is no better than b_unchecked's, so C6 would not pass) but its size is not comparable at 5 seeds. No constant or bar was touched; no bug found. Dev seeds prove nothing for the verdict; the verdict-code line printed "Yes" on them only as a smoke.
**Decision.** Item done. Next, only with the owner's go after seeing the smoke: one locked run of seeds 201-230 (queue the 90 items, `--allow-locked`, merge `build-1b` into main with an `Approved-by`, push the code to the night host, log commit, queue and time here, then `reports/verdict-study1b.md` and the README).


## 2026-11-14: study 1b locked run and verdict (build session)
TLDR: Ran the pre-registered rule once on locked seeds 201-230 and wrote the verdict, because the owner said "Run locked 1b"; the answer is "Yes with a light check", and study 1's verdict "not shown" stands unchanged.
**LOCKED RUN LOG.** 2026-11-14 19:24 on the night host, commit 0aa4cad (main, merge 2215329), queue `lock-sim/fe/arms-201..230`, run with `--allow-locked`, all 90 items ok, about 10 minutes of compute (601 s), daytime, no Skylink job. Each locked seed run once; nothing re-run, nothing tuned. A first start attempt was blocked by the permission system before anything ran; no locked output existed before this run.
**Result.** `reports/verdict-study1b.md`. b-light: D 20 % 60/60 (Wilson 0.94-1.00, median delay 4.4 d), D 10 % 60/60 (7.6 d), D 5 % 39/60, false alarms 0.03 per pump-month, right pump 100 %: C1b passes. Kill rule not triggered. C5 supported (b-light minus b = 48 points at D 20 %). C6 fails: M6 47 (b-light) against 33 (b-unchecked), 78 (b). M7: b-light 100 %, b 54 %, b-unchecked 100 %. C4b: M1 100 %/100 %, M2 1.2 %, M3 94 % (target 95 %, missed by one point; soft, not part of the verdict).
**Read honestly.** Predictions that missed: P5 (b at D 20 % was 52 %, below 55-70 %); P8 (M6 b 78 against about 55, b-light 47 against 25-40; C6's direction was right, size not); detection was higher than predicted (100 % against 93 % and 90 %). The light check lets a few faulty references in (M6 47 against 33), which the kill rule's bars absorb but which is why C6 fails. 100 % on 60 runs per level is on simulated sensors of one invented plant, with the arm settings tuned on study 1's dev seeds. Study 1b does not overturn study 1's verdict.
**Decision.** Study 1b done. No threshold, rule or prediction changed. Night host's checkout is on main at 0aa4cad. Not pushed; no remote.
