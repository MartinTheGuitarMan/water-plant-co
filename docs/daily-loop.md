# Daily loop

How the experiment moves without the owner, the same way as Skylink Station: one pass a day (a scheduled Claude task on the day
host) that orchestrates runs on the night host; one pass, report, stop. The rules in `CLAUDE.md` still hold.

## Offline by design
- **Compute runs on the night host, never on the day host.** The pass (Claude) runs on the day host and only orchestrates: it edits
  code, commits, sends the code to the night host's checkout over ssh (a sync script like Skylink's, git bundles, no GitHub), starts
  the runs there and pulls the results back into `runs/night/`. Tests may run on the day host; simulations and analysis do not.
- **Daytime on the night host only, 07:00-22:00 Europe/Stockholm.** The night window 23:00-06:00 belongs to Skylink until its stop
  rule; runs here are `nice`d, at most 30 minutes of compute per pass, and refuse to start while a Skylink night job runs.
- **Offline.** Simulation and analysis are offline Python on simulated data: no InfluxDB, no Docker stack, no internet. No cloud
  APIs, no downloads, no package or model installs without asking. Minions (local small models through mcp-minions) only with
  `sensitive=true` (local only), and only when a pre-registered arm says so.
- **The only outside steps** are the pass itself (Claude), the ssh hop to the night host, and, when the owner says so, a push.

## The pass
1. **Look.** `git status -sb`, `git log --oneline -5`. Read the newest `JOURNAL.md` entry and the top of `BACKLOG.md`.
   `scripts/night-sync.sh pull`, then `uv run python -m wpc.missed`: note any missed passes in the journal; no backfill.
2. **Pre-registration first.** While `docs/success-criteria.md` has no criteria, the pass writes it, for the first study only
   (virtual pump sensors, level-only): plant and wear model, arms, metrics, pass rules, dev and locked seeds, hypotheses. Commit it on
   its own, with no code in the same commit, then stop and report. The next pass starts building.
3. **Build the next step.** The first open item in `BACKLOG.md`. Small commits, one change at a time, `uv run pytest -q` green before
   each commit, gated on pytest's own exit code: no pipe in front of the commit, which hides a failure.
4. **Run on dev seeds** what the step needs, on the night host (offline, daytime, inside the budget above). Never a locked seed before the verdict step; log every
   locked run in `JOURNAL.md`.
5. **Write up.** In `JOURNAL.md`: one entry per finished item (Why, Result, Read honestly, Decision), and the line
   `Pass YYYY-MM-DD: finding` or `no finding`, ending with `Open ideas: N`. Update `BACKLOG.md`.
6. **Report** (the final message, in Swedish, short): what the pass found, what was built, what is next, and at most one line
   `Behöver dig:` with the default you will take if there is no answer within two passes.

## Definition of done (no forever loop)
The experiment is done at the **first** of these two:
1. **Answered.** The first study's pre-registered pass rule has been applied on the locked seeds and written up in
   `reports/verdict-study1.md` (yes, no or "not shown", with the numbers; a negative answer is done), the README states the answer,
   and the next pass gives `no finding`.
2. **Out of budget.** 21 passes or 2026-11-15, whichever comes first. Then the pass stops building, writes up what exists in the same
   report, labelled "incomplete: budget reached", with what it would take to finish.

**Scope fence.** Only ideas that could change the first study's verdict go into `BACKLOG.md` as open. Everything else (more signals,
the fleet, other methods) goes under **Later** and never blocks done; each later study gets its own pre-registration, budget and
owner's go.

When done, start the report with `STOPP NÅTT` and ask the owner to turn off the scheduled task. Count passes in the journal
(`Pass N of 21`).

## Ask the owner first (in the report, never by waiting mid-pass)
Anything that needs the network; anything on the night host outside this experiment's checkout, or inside Skylink's window; installs or model downloads; anything outside this directory; runs over the
budget; anything that costs money; a GitHub remote or a push. Never change a pre-registered threshold, verdict rule or hypothesis.
