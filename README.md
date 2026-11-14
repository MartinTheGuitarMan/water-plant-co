# Water Plant Co

**A fictional water utility with remote, unattended plants, critical pumps that must not fail, and almost no sensors on them.
How much can it learn about its own equipment from the data it already has?**

The experiments here study one company. The first method is **virtual pump sensors**: can the tanks tell us how the pumps are doing?

Status: **study 1 answered, 2026-11-07: not shown.** On the 15 locked seeds the primary arm detects 63 % of 20 % wear and 47 % of 10 % wear
(bars 90 % and 70 %), with 0.01 false alarms per pump-month and the right pump every time. The same method without the 30 % demand check on the
reference detects every 20 % and 10 % run (100 %), so levels alone can see pump wear when the reference is not starved; as pre-registered,
that is a finding next to the verdict, not the verdict. Numbers: [`reports/verdict-study1.md`](reports/verdict-study1.md). Criteria, arms and seeds: [`docs/success-criteria.md`](docs/success-criteria.md).

Study 1b answered, 2026-11-14: **Yes with a light check.** A new study on 30 new locked seeds changed one thing: the reference check screens sensor faults only
and no longer rejects runs because demand moved. The primary arm (b-light) detects 100 % of 20 % wear and 100 % of 10 % wear (bars 90 % and 70 %),
65 % of 5 % wear, with 0.03 false alarms per pump-month and the right pump every time, and every pump got a reference (the full check: 54 %, and 52 % and 47 % detected).
The demand check was the cause (C5 supported, 48 points). This does not overturn study 1's verdict, which stays "not shown, as registered". Numbers:
[`reports/verdict-study1b.md`](reports/verdict-study1b.md). Criteria: [`docs/success-criteria-1b.md`](docs/success-criteria-1b.md).

## The company and the plant

**Water Plant Co** is a fictional water utility. It runs treatment plants and pump stations spread over a large rural area, most of
them unattended, many of them old. Its pumps are its heart: if one fails, a reservoir drains and a town runs dry. Putting vibration,
current and flow sensors on hundreds of old pumps is not going to happen. What every site already logs is the level in its tanks.

The experiment starts with **one plant**: water is pumped from a clear-water tank up to a reservoir, and consumers draw from the
reservoir. Two pumps alternate. No sensors on them. Later, the **fleet**: many plants and pump stations, where every pump has dozens
of siblings to compare against.

The company is run the way Skylink Station is (loop engineering):

| role | who | does |
|---|---|---|
| **Board / CEO-CTO** | the human owner | decides what the company wants to know, approves anything costly or public |
| **Head of operations, at head office** | Claude | reads every site's daily summaries, compares pumps across the fleet, writes the rules and sends them out |
| **Night-shift operators, on site** | small local models ("minions") | label the odd pump runs the rules leave open; never decide alone |

## First study: virtual pump sensors

**Can changes in tank level alone act as "virtual sensors" that detect pump degradation, early enough to act and without crying wolf?**

The idea in one line: a tank keeps its own accounts. Level change × tank area = inflow − outflow, so every pump start and stop
leaves a mark in the level's slope, and the size of that mark is the pump's flow. A worn pump moves less water against the same lift.

Start with the most basic version: **tank levels only**, no pump on/off signals, no current, no setpoints, and see how far it goes.
Richer signals are later arms, each pre-registered on its own.

## Roadmap: one plant, then the fleet

1. **Study 1, one plant** (now): virtual pump sensors from tank levels alone, at a single plant with two alternating pumps.
2. **Study 2, the fleet, with cross-plant learning through the big brain.** Many plants and pump stations. Each site keeps deciding
   locally with its own rules; once a day head office (Claude, the "big brain") reads every site's pump-run summaries, finds what
   one site has learned that others have not (a wear signature, a demand pattern that fooled a rule, a sensor fault), turns it into
   rules and worked examples, and sends them out to all sites. Sibling pumps of the same model become each other's reference.
   New rules go to a few sites first, with twin sites kept on the old rules, because one bad rule sent out is a bad rule everywhere.
   *Escalate to learn, not to ask forever,* as Skylink found, now across sites.

Each study has its own pre-registration, budget and definition of done; study 2 starts only after study 1 is answered.

## Built on Skylink Station

This is the follow-up to [Skylink Station](https://github.com/MartinTheGuitarMan/skylink-station), and keeps its method and lessons:
- **Simulate with ground truth.** Every pump, demand pattern, wear ramp and sensor fault is drawn from a seed and logged, so every
  alarm can be checked.
- **Pre-register before code.** Criteria, thresholds and guesses are written down first and changed only by dated amendments; locked
  test seeds stay unread until the verdict. Wrong guesses stay in the record.
- **Healthy twins.** Every degraded run has a twin without the wear, identical until onset.
- **Online learning adapts slow wear away; a reference must be checked before it is trusted.** Skylink's slow-wear test (C9)
  missed 5 of 23 runs because sensor faults poisoned its reference.
- **Rules first, small models for the residue, the big brain to teach.** Per-run flow is arithmetic; models only where rules run out.
- **Loop engineering.** The owner is CEO/CTO, Claude is lead engineer and project manager, small local models are the workers.

## Layout (so far)
- `docs/daily-loop.md`: how the experiment runs by itself, offline, one pass a day.
- `docs/design.md`: first design notes (a draft, not pre-registered).
- `docs/success-criteria.md`: the pre-registration for study 1.
- `JOURNAL.md`, `BACKLOG.md`: what was tried and found; what is next.
- `src/wpc/`, `tests/`: code, once the criteria exist.

`make test` runs the tests (none yet).
