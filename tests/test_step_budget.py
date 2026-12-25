"""T-248: the p95 of each step and of the whole run over 10 weekday runs, judged only once 10 such runs exist."""
from datetime import datetime, timedelta

from nifty_analyser.ops.runlog import append_run, budget_report, budget_text

MONDAY = datetime(2026, 1, 5, 19, 0)


def _run(path, start, minutes, seconds):
    append_run(path, start.isoformat(), (start + timedelta(minutes=minutes)).isoformat(), True, [], seconds)


def _weekdays(n):
    days = [MONDAY + timedelta(days=i) for i in range(n * 2)]
    return [d for d in days if d.weekday() < 5][:n]


def test_nine_weekdays_do_not_make_a_p95(tmp_path):
    path = tmp_path / "r.jsonl"
    for day in _weekdays(9):
        _run(path, day, 30, {"a": 100, "b": 300, "c": 200})
    r = budget_report(path)
    assert (r["runs"], r["established"], r["within_budget"]) == (9, False, None)
    assert "p95 not established, 9 of 10" in budget_text(r)


def test_ten_weekdays_are_judged_and_the_two_slowest_named(tmp_path):
    path = tmp_path / "r.jsonl"
    for day in _weekdays(10):
        _run(path, day, 30, {"a": 100, "b": 300, "c": 200})
    r = budget_report(path)
    assert r["established"] and r["within_budget"] is True and r["total_p95_min"] == 30
    assert r["slowest"] == ["b", "c"] and "over 10 weekday runs" in budget_text(r)


def test_over_the_limit_and_older_runs_fall_out(tmp_path):
    path = tmp_path / "r.jsonl"
    days = _weekdays(11)
    _run(path, days[0], 900, {"a": 50000})                       # the eleventh newest weekday
    for day in days[1:]:
        _run(path, day, 50, {"a": 100})
    r = budget_report(path)
    assert r["within_budget"] is False and r["total_p95_min"] == 50 and r["steps_p95"] == {"a": 100.0}


def test_one_run_per_weekday_the_longest_and_no_weekends_or_untimed_runs(tmp_path):
    path = tmp_path / "r.jsonl"
    _run(path, MONDAY, 40, {"a": 400})
    _run(path, MONDAY + timedelta(hours=1), 5, {"a": 5})         # a quick re-run the same day
    _run(path, MONDAY + timedelta(days=5), 90, {"a": 900})       # Saturday
    append_run(path, (MONDAY + timedelta(days=1)).isoformat(), (MONDAY + timedelta(days=1)).isoformat(), False, ["disk"])
    r = budget_report(path)
    assert r["runs"] == 1 and r["total_p95_min"] == 40 and r["steps_p95"] == {"a": 400.0}


def test_no_log_says_so(tmp_path):
    assert "no timed weekday run" in budget_text(budget_report(tmp_path / "none.jsonl"))
