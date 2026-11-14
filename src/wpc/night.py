"""Night-host runner: works through config/queue.txt, or config/default-queue.txt when no pass queued work.

    python -m wpc.night [--allow-locked]

Queue lines: <run-id> <seed> <wpc.module> [args]   (# comments ok). Each item runs as
`nice -n 15 python -m <module> [args] --seed <seed> --out runs/<run-id>`, in the checkout on the night host.

Same limits as a pass (docs/daily-loop.md): 07:00-22:00 Europe/Stockholm, at most 30 minutes of compute a day, refuses while a
Skylink night job runs. Dev seeds only: a locked seed is an error in the default queue, and in the queue unless --allow-locked is
given, which only the verdict step does. Every start appends to runs/night-log.tsv, including the ones that refuse or find nothing.
"""
import argparse
import fcntl
import os
import signal
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Stockholm")
WINDOW = (7, 22)   # hours, start inclusive, end exclusive
BUDGET_S = 30 * 60
DEV_SEEDS = frozenset(range(1, 6)) | frozenset(range(21, 26))          # 21-25: study 1b
LOCKED_SEEDS = frozenset(range(101, 116)) | frozenset(range(201, 231))   # 201-230: study 1b
# The brackets keep pgrep from matching a shell that carries this pattern on its own command line.
SKYLINK_JOBS = "[s]cripts/nightly.sh|[a]gent_proposals.py|[a]gent_eval.py|[s]kylink-sim run"
LOG_COLUMNS = ("date", "time", "commit", "mode", "run_id", "status", "seconds", "note")


class QueueError(ValueError):
    pass


@dataclass(frozen=True)
class Item:
    run_id: str
    seed: int
    module: str
    args: tuple[str, ...] = ()


def parse_queue(text: str, allow_locked: bool = False) -> list[Item]:
    """Every line is checked before anything runs: one bad line refuses the whole queue."""
    items: list[Item] = []
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        f = line.split()
        if len(f) < 3 or not f[1].isdigit():
            raise QueueError(f"line {n}: want <run-id> <seed> <wpc.module> [args]")
        seed = int(f[1])
        if seed in LOCKED_SEEDS and not allow_locked:
            raise QueueError(f"line {n}: locked seed {seed}")
        if seed not in DEV_SEEDS and seed not in LOCKED_SEEDS:
            raise QueueError(f"line {n}: seed {seed} is neither dev nor locked")
        if not f[2].startswith("wpc."):
            raise QueueError(f"line {n}: module {f[2]} is not in wpc")
        if f[0] in {i.run_id for i in items}:
            raise QueueError(f"line {n}: run id {f[0]} twice")
        items.append(Item(f[0], seed, f[2], tuple(f[3:])))
    return items


def in_window(now: datetime) -> bool:
    return WINDOW[0] <= now.astimezone(TZ).hour < WINDOW[1]


def skylink_busy() -> bool:
    return subprocess.run(["pgrep", "-f", SKYLINK_JOBS], capture_output=True).returncode == 0


def read_log(path: Path) -> list[dict]:
    rows = []
    for line in path.read_text().splitlines() if path.exists() else []:
        f = line.split("\t")
        if len(f) == len(LOG_COLUMNS):
            rows.append(dict(zip(LOG_COLUMNS, f)))
    return rows


def spent_today(rows: list[dict], today: str) -> float:
    return sum(float(r["seconds"]) for r in rows if r["date"] == today)


def pending(items: list[Item], rows: list[dict], commit: str, fallback: bool) -> list[Item]:
    """A queued run is done once it ended ok. A default-queue run counts per commit: new code, new run."""
    ok = {(r["run_id"], r["commit"]) for r in rows if r["status"] == "ok"}
    if fallback:
        return [i for i in items if (i.run_id, commit) not in ok]
    return [i for i in items if i.run_id not in {run_id for run_id, _ in ok}]


def command(item: Item, out: Path) -> list[str]:
    return ["nice", "-n", "15", sys.executable, "-m", item.module, *item.args, "--seed", str(item.seed), "--out", str(out)]


def run_item(item: Item, root: Path, limit_s: float) -> tuple[str, float, str]:
    """Runs one item in its own process group, so a cut takes its children along."""
    out = root / "runs" / item.run_id
    out.mkdir(parents=True, exist_ok=True)
    started = datetime.now().timestamp()
    with (out / "stdout.log").open("ab") as log:
        p = subprocess.Popen(command(item, out), cwd=root, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            code = p.wait(timeout=limit_s)
            status, note = ("ok", "-") if code == 0 else ("failed", f"exit {code}")
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            status, note = "cut", "budget"
    return status, datetime.now().timestamp() - started, note


def night(root: Path, allow_locked: bool = False, now: datetime | None = None, busy=skylink_busy, commit: str | None = None) -> str:
    """One start of the runner; returns its mode. Takes `now`, `busy` and `commit` so the rules can be tested without a clock."""
    now = now or datetime.now(TZ)
    commit = commit or subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
    today = now.astimezone(TZ).date().isoformat()
    log_path = root / "runs" / "night-log.tsv"
    log_path.parent.mkdir(exist_ok=True)

    def log(mode: str, run_id: str, status: str, seconds: float, note: str) -> None:
        stamp = now.astimezone(TZ).strftime("%H:%M")
        with log_path.open("a") as f:
            f.write("\t".join((today, stamp, commit, mode, run_id, status, f"{seconds:.0f}", note)) + "\n")

    with (root / "runs" / ".night.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log("refused", "-", "-", 0, "another runner is active")
            return "refused"
        if not in_window(now):
            log("refused", "-", "-", 0, "outside the window")
            return "refused"
        if busy():
            log("refused", "-", "-", 0, "a Skylink night job is running")
            return "refused"
        rows = read_log(log_path)
        try:
            queue = pending(parse_queue((root / "config" / "queue.txt").read_text(), allow_locked), rows, commit, False)
            fallback = not queue
            items = queue or pending(parse_queue((root / "config" / "default-queue.txt").read_text()), rows, commit, True)
        except (QueueError, OSError) as e:
            log("refused", "-", "-", 0, f"bad queue: {e}")
            return "refused"
        if not items:
            log("idle", "-", "-", 0, "nothing queued, fallback empty")
            return "idle"
        mode = "fallback" if fallback else "queue"
        left = BUDGET_S - spent_today(rows, today)
        for item in items:
            if left <= 0:
                log(mode, item.run_id, "skipped", 0, "budget")
                continue
            status, seconds, note = run_item(item, root, left)
            left -= seconds
            log(mode, item.run_id, status, seconds, note)
        return mode


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-locked", action="store_true", help="the verdict step only")
    a = ap.parse_args()
    print(night(Path.cwd(), a.allow_locked))


if __name__ == "__main__":
    main()
