"""Which days had no daily pass? Read by the pass after `night-sync.sh pull`; prints a line for the journal, changes nothing.

    python -m wpc.missed [--journal JOURNAL.md] [--log runs/night/night-log.tsv] [--today YYYY-MM-DD]

A pass leaves a `Pass YYYY-MM-DD:` line in the journal. A missed pass is a day since the last such line with none of its own; the
night log says what the night host did that day. No backfill: the pass notes the gap and carries on.
"""
import argparse
import re
from datetime import date, timedelta
from pathlib import Path

from wpc.night import read_log


def pass_dates(journal: str) -> list[date]:
    return sorted(date.fromisoformat(d) for d in set(re.findall(r"^Pass (\d{4}-\d{2}-\d{2}):", journal, re.M)))


def missed(journal: str, rows: list[dict], today: date) -> list[tuple[date, str]]:
    dates = pass_dates(journal)
    if not dates:
        return []
    days = [dates[-1] + timedelta(days=n) for n in range(1, (today - dates[-1]).days)]
    return [(d, ",".join(sorted({r["mode"] for r in rows if r["date"] == d.isoformat()})) or "night host silent") for d in days]


def line(gaps: list[tuple[date, str]]) -> str:
    if not gaps:
        return "no missed passes"
    return f"Missed passes: {len(gaps)}: " + "; ".join(f"{d} ({what})" for d, what in gaps) + "."


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--journal", default="JOURNAL.md")
    ap.add_argument("--log", default="runs/night/night-log.tsv")
    ap.add_argument("--today", default=date.today().isoformat())
    a = ap.parse_args()
    print(line(missed(Path(a.journal).read_text(), read_log(Path(a.log)), date.fromisoformat(a.today))))


if __name__ == "__main__":
    main()
