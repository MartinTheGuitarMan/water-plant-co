from datetime import date

from wpc.missed import line, missed, pass_dates

JOURNAL = "## x\nPass 2026-10-29: no finding. Open ideas: 4\nnot a Pass 2026-10-30: line\n"


def test_pass_dates_reads_only_line_starts():
    assert pass_dates(JOURNAL) == [date(2026, 10, 29)]


def test_no_gap_on_the_next_day():
    assert line(missed(JOURNAL, [], date(2026, 10, 30))) == "no missed passes"


def test_gap_names_what_the_night_host_did():
    rows = [{"date": "2026-10-30", "mode": "fallback"}]
    gaps = missed(JOURNAL, rows, date(2026, 11, 1))
    assert gaps == [(date(2026, 10, 30), "fallback"), (date(2026, 10, 31), "night host silent")]
    assert line(gaps).startswith("Missed passes: 2:")


def test_empty_journal_has_no_gaps():
    assert missed("", [], date(2026, 11, 1)) == []
