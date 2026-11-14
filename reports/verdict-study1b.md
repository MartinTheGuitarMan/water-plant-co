# Study 1b verdict: does a lighter reference check fix the starved reference?

TLDR: **Yes with a light check: tank levels alone detect pump wear when the reference check screens sensor faults only**, because the pre-registered pass rule of study 1b, applied once to the 30 locked seeds with the frozen settings, passes C1b; study 1's verdict (not shown) is unchanged.

Locked seeds 201-230, run once, settings frozen as in the 2026-11-06 amendment, primary arm b-light (light reference check). Simulated, fictional plant; no real data.

## C1b (primary arm b-light)

| Part | Result | Bar | Met |
|---|---|---|---|
| D = 20 % detection | 100 % (60/60, Wilson 0.94-1.00) | >= 90 % | True |
| D = 20 % median delay | 4.4 d | <= 7 d | True |
| D = 10 % detection | 100 % (60/60, Wilson 0.94-1.00) | >= 70 % | True |
| D = 10 % median delay | 7.6 d | <= 14 d | True |
| False alarms per pump-month | 0.03 over 1176.0 pump-months | <= 0.5 | True |
| Right pump | 100 % | >= 90 % | True |

D = 5 % probe (no pass rule): 65 % (39/60).

## Arms side by side (frozen settings)

| Arm | D 20 % | D 10 % | D 5 % | false / pump-month | right pump | M6 | M7 pumps with a reference |
|---|---|---|---|---|---|---|---|
| b_light | 100 % | 100 % | 65 % | 0.03 | 100 % | 47 | 100 % |
| b | 52 % | 47 % | 40 % | 0.06 | 98 % | 78 | 54 % |
| b_unchecked | 100 % | 100 % | 63 % | 0.02 | 100 % | 33 | 100 % |

## C5 was the demand check the cause? (diagnostic)

**supported.** b-light minus b at D = 20 %: 48 points (supported needs b-light to meet C1b's detection bars and a gain of at least 20; falsified if b-light misses the D = 20 % bar while b-unchecked meets it, or the gain is within 10 points).

## C6 the check earns its place

M6 b-light 47 against b-unchecked 33: fail. Reported, not part of the verdict.

## Kill rule

not triggered.

## C4b front end (soft)

M1 precision 100 %, recall 100 %; M2 median error 1.2 %; M3 94 %. Targets: 98 %, 98 %, 3 %, 95 %.

## Predictions written before any run (section 6), next to the result

| # | Prediction | Result |
|---|---|---|
| P1 | M7 b-light >= 95 % (b about 55 %, b-unchecked about 100 %) | b-light 100 %, b 54 %, b-unchecked 100 % |
| P2 | b-light detection 93 % at D 20 %, 90 % at D 10 %, 55 % at D 5 % | 100 %, 100 %, 65 % |
| P3 | median delay 3-5 d at D 20 %, 5-9 d at D 10 % | 4.4 d, 7.6 d |
| P4 | false alarms 0.03 per pump-month; right pump >= 98 % | 0.03; 100 % |
| P5 | b: 55-70 % at D 20 %, 40-55 % at D 10 %; b-unchecked 95-100 % at both | b 52 %, 47 %; b-unchecked 100 %, 100 % |
| P6 | C1b passes (about 70 %) | passes |
| P7 | C5 supported (about 65 %) | supported |
| P8 | C6 does not pass cleanly; M6 about 55 (b), 28 (b-unchecked), 25-40 (b-light) | C6 fail; M6 78, 33, 47 |

