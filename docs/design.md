# Design notes (draft, not pre-registered)

Thinking aloud before the pre-registration. Nothing here is a criterion; `docs/success-criteria.md` will fix what counts.

## Plant model (first version)
- **Clear-water tank** (source) → **pumps** (two, alternating duty; one may also run alone) → **reservoir** (destination) →
  consumers. Optional inflow to the clear-water tank from treatment, roughly steady.
- **Control:** level-based on/off. A pump starts when the reservoir falls to a low setpoint and stops at a high one. Duty alternates
  each start. Unknown to the analysis in the level-only arm.
- **Pump physics:** flow from the intersection of a pump curve (head vs flow, a quadratic) with a system curve (static lift between
  the two levels plus friction). Wear = the pump curve shrinks (less flow at the same head); clogging = more friction on one pump.
- **Demand:** daily pattern (morning and evening peaks), weekly variation, noise, rare bursts (firefighting, a burst main).
- **Tanks:** area as a function of level (vertical cylinder first, other shapes later).
- **Level sensors:** sampling interval, resolution (quantisation), noise, and the sensor faults Skylink already models (spike,
  stuck, drift, step, dropout). Logged by the control system, maybe only every minute or as change-of-value.

## What level-only can see
- Level slope × area = net flow. A pump start or stop is a kink in the reservoir slope (and the opposite kink in the source tank).
- Per pump run: estimated flow = area × (slope while on − slope just before and after), demand taken from either side of the run.
- Lift during the run = level difference between the tanks (plus a fixed geodetic offset, which cancels when comparing runs).
- Health signal: flow at a given lift against the same pump's early, checked reference. With two alternating pumps, each is the
  other's reference, and a change in only one is the strongest evidence of wear.
- Cruder backups: run length per fill, duty cycle, starts per day, refill time from the low to the high setpoint.

## Hard parts (to pre-register against)
- Which pump ran? Without on/off signals, alternation must be inferred (start order, flow signature). Wrong attribution hides wear.
- Demand changes during a run; long runs make the before/after estimate noisy.
- Resolution and sampling decide the smallest visible change: a 1 cm step on a slow fill gives a coarse slope.
- Leaks, valve changes and demand growth look like wear; several pumps on the same tank help separate them (a leak hits all).
- A poisoned reference (the Skylink C9 lesson): faults or unusual weeks in the reference window.

## Candidate arms (to be fixed in the pre-registration)
- (a) online-only: a model that tracks fill times and adapts (expected to adapt wear away).
- (b) rules: per-run flow vs a frozen, checked reference per pump, with persistence.
- (c) pump-vs-pump: the ratio of the two pumps' flows at matched lift.
- Later, each as its own amendment: pump on/off states known; motor current; a small model for the residue (odd runs).
- Last: the fleet. Many sites with the same pump models; sibling pumps as the reference, fleet-wide rules from head office, and a
  canary rollout (a few sites first, twin sites on the old rules), because one bad rule sent out is a bad rule everywhere.

## Measures (draft)
Detection delay from wear onset, smallest detectable flow loss (e.g. 5 / 10 / 20 %), false alarms per pump per month in healthy
stretches, right-pump attribution rate, robustness to level-sensor faults.

## Night fallback (requirement for the night-host plumbing)
The day host is often off, so a pass may not run for days. The night host should not idle on those days.
- **Default queue.** A config file in the repo lists the runs to do when no pass queued work. Dev seeds only; a locked seed in it is
  an error. It runs on whatever code the checkout has and records the commit hash it ran, next to the results.
- **Same limits as a pass.** Daytime window, compute budget, offline, nice, refuse while a Skylink night job runs.
- **No cover-up.** The next pass compares the run log with its own dates, notes missed passes in `JOURNAL.md`, and carries on. It
  does not backfill or pretend they ran.
- **Empty for now.** What goes in the queue is decided once the simulator exists. Until then the night logs
  "nothing queued, fallback empty".

