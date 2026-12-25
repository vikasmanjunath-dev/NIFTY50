"""A broken source is named; a good one passes (T-249)."""
from datetime import date

import pandas as pd

from nifty_analyser.data.contracts import Contract, check, check_all, hold_aside

C = Contract("x.parquet", ("event_time", "close"), 3, 4, positive=("close",))
GOOD = pd.DataFrame({"event_time": pd.date_range("2026-12-21", periods=3), "close": [1.0, 2.0, 3.0]})


def test_each_fault_is_reported():
    today = date(2026, 12, 24)
    assert check(GOOD, C, today) == []
    assert "missing columns" in check(GOOD.drop(columns="close"), C, today)[0]
    assert "rows" in check(GOOD.head(1), C, today)[0]
    assert "days old" in check(GOOD, C, date(2027, 1, 10))[0]
    assert "below zero" in check(GOOD.assign(close=[1.0, 0.0, 2.0]), C, today)[0]


def test_an_unreadable_file_is_a_problem_not_a_crash(tmp_path):
    (tmp_path / "x.parquet").write_text("not parquet")
    assert "unreadable" in check_all(date(2026, 12, 24), tmp_path, (C,))["x.parquet"][0]
    assert "unreadable" in check_all(date(2026, 12, 24), tmp_path / "none", (C,))["x.parquet"][0]


def test_a_damaged_file_is_set_aside_and_the_good_copy_returns(tmp_path):
    raw, keep = tmp_path / "raw", tmp_path / "keep"
    raw.mkdir()
    GOOD.to_parquet(raw / "x.parquet")
    today = date(2026, 12, 24)
    assert hold_aside(today, keep, raw, (C,)) == []
    (raw / "x.parquet").write_text("half a download")
    done = hold_aside(today, keep, raw, (C,))
    assert "restored" in done[0] and len(pd.read_parquet(raw / "x.parquet")) == 3
    assert (keep / "quarantine" / "2026-12-24-x.parquet").read_text() == "half a download"
    assert hold_aside(date(2027, 3, 1), keep, raw, (C,)) == []          # old is not damaged


def test_without_a_good_copy_the_file_stays(tmp_path):
    raw, keep = tmp_path / "raw", tmp_path / "keep"
    raw.mkdir()
    GOOD.head(1).to_parquet(raw / "x.parquet")
    assert "no good copy" in hold_aside(date(2026, 12, 24), keep, raw, (C,))[0]
    assert len(pd.read_parquet(raw / "x.parquet")) == 1
