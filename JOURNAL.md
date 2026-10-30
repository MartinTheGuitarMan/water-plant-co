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
