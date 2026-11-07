# Backlog (ranked; shown five at a time)

1. ~~**Pre-registration**~~ done 2026-10-29 (`docs/success-criteria.md`).
2. ~~**Night-host plumbing**~~ done 2026-10-30 (`scripts/night-sync.sh`, `wpc.night`, `wpc.missed`). The default queue stays empty
   until the simulator exists. Open: nothing on the night host starts the runner by itself yet; a timer there is outside the
   owner's approval (checkout and packages), so the fallback only runs when a pass says `night-sync.sh run`. Asked in the report.
3. ~~**Simulator**~~ done 2026-10-31 (`wpc.sim`): two tanks, two alternating pumps, curves, demand, sensor faults, wear, truth logs.
   Dev seeds 1-5 are in the default queue (60 scenarios, 12 MB, under a minute on the night host).
4. **Level-only analysis**: ~~run detection from slope kinks, per-run flow and lift, run checks, M1 and M2~~ done 2026-11-01
   (`wpc.frontend`, `wpc.score`). ~~Pump attribution (M3)~~ done 2026-11-02 (`wpc.attribute`): 94.0 % on dev seeds; a lost run still
   shifts the labels, with no safe repair yet. ~~Frozen checked reference and arm (b), with (b-unchecked)~~ done 2026-11-03 (`wpc.reference`, `wpc.armscore`): as written, 53 % of pumps get a reference and arm (b) detects 13 of 30 dev wear runs; unchecked, all D ≥ 10 % runs. ~~Arm (c)~~ done 2026-11-04 (`reference.relative_alarms`): quiet (0.01 false per pump-month) but 8/30 detected. ~~Arm (a)~~ done 2026-11-05 (`wpc.adaptive`): fill time follows demand; no setting both quiet and wear-sensitive. Freeze amendment done 2026-11-06 (primary (b), 5 %/5). Next: the verdict. Owner's question open:
   the 30 % demand check leaves 43 % of pumps without a reference (journal 2026-11-01); it stands as written unless the owner says otherwise.
   **Checked reference** (moved from Skylink, C9 follow-up): Skylink's frozen 2-day reference missed 5 of 23 dev runs, each time
   because sensor faults fell inside it. Here the reference is built only from runs that pass checks (level sensor sane, no fault
   flags, demand inside its usual band), and the check itself is pre-registered.
5. ~~**Verdict**~~ done 2026-11-07: "not shown" (`reports/verdict-study1.md`). Original: the pass rule on the locked seeds, `reports/verdict-study1.md`, the answer in the README (definition of done).

## Later (outside study 1; never blocks done)
- **Later arms**, one amendment each: pump on/off known; motor current; a small model for odd runs.
- **Study 2: the fleet, cross-plant learning through the big brain.** Many sites of the same pump models; head office (Claude)
  reads every site's daily pump-run summaries, distils what one site learned into rules and examples for all; sibling pumps as the
  reference; canary rollout with twin sites. Starts only after study 1 is answered; its own pre-registration, budget and go.
- **Public or not**: decide with the owner before any GitHub remote.
