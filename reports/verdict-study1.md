# Study 1 verdict: virtual pump sensors from tank levels

TLDR: **Not shown**, because the pre-registered pass rule, applied once to the 15 locked seeds with the frozen settings, fails C1; the numbers are below.

Locked seeds 101-115, run once, frozen settings of the 2026-11-06 amendment, primary arm (b) with the 30 % demand check as written. Simulated, fictional plant; no real data.

## C1 (primary arm b)

| Part | Result | Bar | Met |
|---|---|---|---|
| D = 20 % detection | 63 % (19/30, Wilson 0.46-0.78) | >= 90 % | False |
| D = 20 % median delay | 2.7 d | <= 7 d | True |
| D = 10 % detection | 47 % (14/30, Wilson 0.30-0.64) | >= 70 % | False |
| D = 10 % median delay | 8.0 d | <= 14 d | True |
| False alarms per pump-month | 0.01 over 270.9 pump-months | <= 0.5 | True |
| Right pump | 100 % | >= 90 % | True |

D = 5 % probe (no pass rule): 43 % (13/30).

## Arms side by side (frozen settings)

| Arm | D 20 % | D 10 % | D 5 % | false / pump-month | M6 |
|---|---|---|---|---|---|
| b | 63 % | 47 % | 43 % | 0.01 | 27 |
| b_unchecked | 100 % | 100 % | 60 % | 0.02 | 14 |
| c | 27 % | 23 % | 23 % | 0.01 | 43 |
| a | 43 % | 37 % | 30 % | 0.13 | 73 |

## C2 frozen beats adaptive: slow ramps, D >= 10 %

Gap (b minus a) 17 points; bar 20. Fail.

## C3 the check earns its place

M6 arm (b) 27 against (b-unchecked) 14: fail.

## C4 front end (soft)

M1 precision 100 %, recall 100 %; M2 median error 1.1 %; M3 95 %. Targets: 98 %, 98 %, 3 %, 95 %.

