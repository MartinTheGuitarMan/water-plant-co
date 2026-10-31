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
