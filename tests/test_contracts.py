"""A broken source is named; a good one passes (T-249)."""
from datetime import date

import pandas as pd

from nifty_analyser.data.contracts import Contract, check, check_all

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
