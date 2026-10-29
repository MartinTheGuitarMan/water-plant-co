# Backlog (ranked; shown five at a time)

1. ~~**Pre-registration**~~ done 2026-10-29 (`docs/success-criteria.md`).
2. **Night-host plumbing** (owner's OK given 2026-10-25, once, for exactly this: the checkout on the night host and installing
   this repo's Python packages there with uv): a checkout of this repo on the night host and a sync script (git bundles
   over ssh, like Skylink's `night-sync.sh`) with status / push / run / pull, refusing while a Skylink night job runs.
   **Night fallback** (learned from Skylink: no pass ran 2026-10-26 to 10-28, so its night host idled three nights on stale code;
   here no entry exists for the same dates). Part of this item, see `docs/design.md`:
   - When no pass queued work, the night host runs an explicit **default queue** from a config file (dev seeds only, never locked
     seeds), on whatever code it has, and records the commit it ran. It keeps every rule of `docs/daily-loop.md` (window, budget,
     offline, refuses while a Skylink night job runs).
   - The next daily pass detects missed passes and notes them in `JOURNAL.md`; it does not work around them.
   - The queue's contents are decided when the simulator exists (item 3). Until then it is empty and the night logs "nothing
     queued, fallback empty".
3. **Simulator** with ground truth: two tanks, two alternating pumps, pump and system curves, demand, level-sensor faults, wear.
4. **Level-only analysis**: run detection from slope kinks, per-run flow and lift, pump attribution, frozen checked reference.
   **Checked reference** (moved from Skylink, C9 follow-up): Skylink's frozen 2-day reference missed 5 of 23 dev runs, each time
   because sensor faults fell inside it. Here the reference is built only from runs that pass checks (level sensor sane, no fault
   flags, demand inside its usual band), and the check itself is pre-registered.
5. **Verdict**: the pass rule on the locked seeds, `reports/verdict-study1.md`, the answer in the README (definition of done).

## Later (outside study 1; never blocks done)
- **Later arms**, one amendment each: pump on/off known; motor current; a small model for odd runs.
- **Study 2: the fleet, cross-plant learning through the big brain.** Many sites of the same pump models; head office (Claude)
  reads every site's daily pump-run summaries, distils what one site learned into rules and examples for all; sibling pumps as the
  reference; canary rollout with twin sites. Starts only after study 1 is answered; its own pre-registration, budget and go.
- **Public or not**: decide with the owner before any GitHub remote.
