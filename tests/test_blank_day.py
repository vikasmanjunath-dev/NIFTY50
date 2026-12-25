"""A blank newest bar is filled from the exchange only when the two sources are on the same price basis (T-349, B-101)."""
import numpy as np
import pandas as pd

from nifty_analyser.data.blank_day import blank_names, repair, safe_rows


def frame(closes):
    days = pd.date_range("2026-12-21", periods=len(closes), freq="B", tz="Asia/Kolkata")
    return pd.DataFrame({"event_time": days, "close": closes})


def exchange(prev: dict, today: dict):
    def nse(day):
        closes = today if day == "2026-12-23" else prev
        return pd.DataFrame([{"instrument_id": i, "open": c, "high": c, "low": c, "close": c, "volume": 10.0} for i, c in closes.items()])
    return nse


def test_only_names_blank_on_the_newest_day_are_listed():
    day, blank = blank_names({"A": frame([1.0, 2.0, np.nan]), "B": frame([1.0, 2.0, 3.0]), "gone": frame([1.0, np.nan])})
    assert day == "2026-12-23" and blank == {"A": ("2026-12-22", 2.0)}


def test_a_different_basis_a_wild_move_and_a_missing_name_are_refused():
    blank = {i: ("2026-12-22", 100.0) for i in ("ok", "split", "wild", "absent")}
    rows, refused = safe_rows("2026-12-23", blank, exchange({"ok": 100.1, "split": 200.0, "wild": 100.0},
                                                            {"ok": 101.0, "split": 101.0, "wild": 130.0}))
    assert list(rows.instrument_id) == ["ok"]
    assert set(refused) == {"split", "wild", "absent"}


def test_repair_stores_the_rows_once(tmp_path):
    path = tmp_path / "missing.parquet"
    frames = {"A": frame([99.0, 100.0, np.nan])}
    for _ in range(2):
        assert repair(frames, exchange({"A": 100.0}, {"A": 101.0}), path) == ["A"]
    stored = pd.read_parquet(path)
    assert len(stored) == 1 and stored.anchor_day[0] == "2026-12-22" and stored.close[0] == 101.0


def test_nothing_blank_means_no_exchange_request():
    def fail(day):
        raise AssertionError("no request expected")
    assert repair({"A": frame([1.0, 2.0])}, fail) == []
