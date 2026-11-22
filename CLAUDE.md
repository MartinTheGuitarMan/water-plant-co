# water-plant-co

Simulated, pre-registered experiments on Water Plant Co, a fictional water utility. First study: virtual pump sensors (can tank
levels alone detect pump degradation at a remote plant?). The follow-up to skylink-station; same method. Status: study 1 pre-registered (2026-10-29), night-host plumbing, simulator, level-only front end, pump attribution and arms (a), (b) and (c) built, arms frozen 2026-11-06, verdict 2026-11-07: not shown (see README).
It runs like Skylink: one autonomous daily pass (scheduled on the day host) that runs the compute on the **night host**, in daytime
outside Skylink's night window, following `docs/daily-loop.md`; **offline** (local simulation and analysis, local models only, no
cloud, no internet). Never compute on the day host.

## Rules
- **Clean-room and generic.** Invented, simulated data only. No real plant, site, client, employer, product or person; no real
  numbers copied from anywhere. If something sounds like a real installation, leave it out.
- **Pre-register before code.** Criteria, thresholds, hypotheses, arms, metrics and seeds go into `docs/success-criteria.md` first,
  in their own commit. After that, changes only in its dated Amendments section, with a reason; never edit a threshold in place.
- **Seeds.** Dev seeds for building and tuning; locked seeds for the verdict only, never read before. Log every locked run in
  `JOURNAL.md`.
- **Every degraded run has a healthy twin** (same seed, no wear). Every model arm has a twin without the model on the same data.
- **Rules first.** Numbers come from scripts against the simulator's truth, never from a model's say-so. Models propose, rules decide.
- **One change at a time**, one logical change per commit, tests green before each commit.
- **Start level-only.** Pump on/off states, current, setpoints or flow meters are later arms, each with its own amendment.
- **The public setup is general**: machines by role, no personal paths, names or emails, no secrets (`.env` is ignored).
- Never push without the owner's go. Public on GitHub (MartinTheGuitarMan/water-plant-co, MIT) since 2026-11-22: everything committed is public, so keep it generic and invented.
- `JOURNAL.md`: one entry per step (why, result, read honestly, decision). `BACKLOG.md`: ranked ideas, five at a time.
