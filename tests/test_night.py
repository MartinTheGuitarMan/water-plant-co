import sys
import time
from datetime import datetime

import pytest

from wpc import night
from wpc.night import BUDGET_S, TZ, Item, QueueError, parse_queue, pending, read_log

NOON = datetime(2026, 10, 30, 12, 0, tzinfo=TZ)


@pytest.fixture
def root(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "queue.txt").write_text("# nothing\n")
    (tmp_path / "config" / "default-queue.txt").write_text("")
    return tmp_path


def go(root, now=NOON, busy=lambda: False, commit="abc1234", **kw):
    return night.night(root, now=now, busy=busy, commit=commit, **kw)


def log(root):
    return read_log(root / "runs" / "night-log.tsv")


def fake_command(monkeypatch, code):
    monkeypatch.setattr(night, "command", lambda item, out: [sys.executable, "-c", code])


def test_parse_queue_reads_items_and_comments():
    q = parse_queue("# head\nr1 3 wpc.sim --days 63  # note\n\n")
    assert q == [Item("r1", 3, "wpc.sim", ("--days", "63"))]


@pytest.mark.parametrize("line", ["r1 101 wpc.sim", "r1 115 wpc.sim", "r1 6 wpc.sim", "r1 x wpc.sim", "r1 1", "r1 1 os"])
def test_parse_queue_refuses_bad_lines(line):
    with pytest.raises(QueueError):
        parse_queue(line)


def test_locked_seed_needs_the_verdict_flag():
    assert parse_queue("r1 101 wpc.sim", allow_locked=True)[0].seed == 101


def test_duplicate_run_id_refused():
    with pytest.raises(QueueError):
        parse_queue("r1 1 wpc.sim\nr1 2 wpc.sim")


@pytest.mark.parametrize("hour,expected", [(6, False), (7, True), (21, True), (22, False), (23, False)])
def test_window(hour, expected):
    assert night.in_window(NOON.replace(hour=hour)) is expected


def test_empty_queues_log_the_idle_line(root):
    assert go(root) == "idle"
    assert log(root)[0]["note"] == "nothing queued, fallback empty"
    assert log(root)[0]["commit"] == "abc1234"


def test_refuses_outside_the_window_and_runs_nothing(root, monkeypatch):
    (root / "config" / "queue.txt").write_text("r1 1 wpc.sim")
    fake_command(monkeypatch, "raise SystemExit('must not run')")
    assert go(root, now=NOON.replace(hour=23)) == "refused"
    assert log(root)[0]["note"] == "outside the window"


def test_refuses_while_skylink_runs(root):
    (root / "config" / "queue.txt").write_text("r1 1 wpc.sim")
    assert go(root, busy=lambda: True) == "refused"
    assert "Skylink" in log(root)[0]["note"]


def test_locked_seed_in_default_queue_refuses_even_with_the_flag(root):
    (root / "config" / "default-queue.txt").write_text("r1 101 wpc.sim")
    assert go(root, allow_locked=True) == "refused"
    assert "locked seed" in log(root)[0]["note"]


def test_queue_runs_before_fallback_and_only_once(root, monkeypatch):
    (root / "config" / "queue.txt").write_text("q1 1 wpc.sim")
    (root / "config" / "default-queue.txt").write_text("d1 2 wpc.sim")
    fake_command(monkeypatch, "pass")
    assert go(root) == "queue"
    assert log(root)[-1]["run_id"] == "q1"
    assert go(root) == "fallback"
    assert log(root)[-1]["run_id"] == "d1"
    assert go(root) == "idle"


def test_fallback_runs_again_on_new_code(root, monkeypatch):
    (root / "config" / "default-queue.txt").write_text("d1 2 wpc.sim")
    fake_command(monkeypatch, "pass")
    assert go(root) == "fallback"
    assert go(root, commit="def5678") == "fallback"
    assert [r["commit"] for r in log(root)] == ["abc1234", "def5678"]


def test_failed_run_is_logged_and_stays_pending(root, monkeypatch):
    (root / "config" / "queue.txt").write_text("q1 1 wpc.sim")
    fake_command(monkeypatch, "raise SystemExit(3)")
    assert go(root) == "queue"
    assert (log(root)[0]["status"], log(root)[0]["note"]) == ("failed", "exit 3")
    assert pending([Item("q1", 1, "wpc.sim")], log(root), "abc1234", False)


def test_run_is_cut_at_the_budget(root, monkeypatch):
    (root / "config" / "queue.txt").write_text("q1 1 wpc.sim")
    monkeypatch.setattr(night, "BUDGET_S", 0.2)
    fake_command(monkeypatch, "import time; time.sleep(30)")
    started = time.time()
    go(root)
    assert time.time() - started < 10
    assert log(root)[0]["status"] == "cut"


def test_budget_is_per_day_across_starts(root, monkeypatch):
    (root / "config" / "queue.txt").write_text("q1 1 wpc.sim")
    (root / "runs").mkdir()
    line = "\t".join(("2026-10-30", "08:00", "abc1234", "queue", "q0", "ok", str(BUDGET_S), "-"))
    (root / "runs" / "night-log.tsv").write_text(line + "\n")
    fake_command(monkeypatch, "raise SystemExit('must not run')")
    go(root)
    assert (log(root)[-1]["status"], log(root)[-1]["note"]) == ("skipped", "budget")


def test_skylink_pattern_does_not_match_itself():
    import re
    assert not re.search(night.SKYLINK_JOBS, f"bash -c pgrep -f '{night.SKYLINK_JOBS}'")
    assert re.search(night.SKYLINK_JOBS, "/bin/bash scripts/nightly.sh")


def test_study_1b_seeds_dev_21_to_25_and_locked_201_to_230():
    assert [parse_queue(f"r{s} {s} wpc.sim")[0].seed for s in (21, 25)] == [21, 25]
    for s in (20, 26, 200, 231, 6):
        with pytest.raises(QueueError):
            parse_queue(f"r {s} wpc.sim")
    for s in (201, 230):
        with pytest.raises(QueueError, match="locked seed"):
            parse_queue(f"r {s} wpc.sim")
        assert parse_queue(f"r {s} wpc.sim", allow_locked=True)[0].seed == s
