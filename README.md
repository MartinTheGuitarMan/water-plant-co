# Virtual Pump Sensor

**A remote water treatment plant, critical pumps that must not fail, and not a single sensor on them. Can the tanks tell us how the
pumps are doing?**

Status: **not started.** The repo exists; no criteria, code or numbers yet. The pre-registration comes first
([`docs/success-criteria.md`](docs/success-criteria.md)).

## The plant

A fictional treatment plant in a remote place, run unattended. Water is pumped from a clear-water tank up to a reservoir, and
consumers draw from the reservoir. The pumps are the plant's heart: if one fails, the reservoir drains. They carry no vibration,
current or flow sensors. What the control system *does* log is the level in each tank.

## The question

**Can changes in tank level alone act as "virtual sensors" that detect pump degradation, early enough to act and without crying wolf?**

The idea in one line: a tank keeps its own accounts. Level change × tank area = inflow − outflow, so every pump start and stop
leaves a mark in the level's slope, and the size of that mark is the pump's flow. A worn pump moves less water against the same lift.

Start with the most basic version: **tank levels only**, no pump on/off signals, no current, no setpoints, and see how far it goes.
Richer signals are later arms, each pre-registered on its own.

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
- `docs/design.md`: first design notes (a draft, not pre-registered).
- `docs/success-criteria.md`: the pre-registration, empty until written.
- `JOURNAL.md`, `BACKLOG.md`: what was tried and found; what is next.
- `src/vps/`, `tests/`: code, once the criteria exist.

`make test` runs the tests (none yet).
