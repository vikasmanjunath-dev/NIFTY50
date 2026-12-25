import pandas as pd

from nifty_analyser.ops.intraday_alerts import TEXT, Alerts
from nifty_analyser.ops.wording import banned

T = lambda m: pd.Timestamp("2026-12-17 10:00", tz="Asia/Kolkata") + pd.Timedelta(minutes=m)  # noqa: E731


def test_a_condition_fires_once_then_again_only_after_turning_off():
    a = Alerts()
    on, off = [{"symbol": "AAA", "spike": True}], [{"symbol": "AAA", "spike": False}]
    assert a.check(T(0), on) == ["AAA: volume far above its usual for this time"]
    assert a.check(T(5), on) == []            # still on: silent
    assert a.check(T(10), off) == [] and len(a.check(T(15), on)) == 1   # off then on: fires again


def test_the_same_bar_is_never_processed_twice_and_two_symbols_are_independent():
    a = Alerts()
    s = [{"symbol": "A", "vwap_z": 2.5}, {"symbol": "B", "vwap_z": -2.1}]
    assert sorted(a.check(T(0), s)) == ["A: price 2 or more deviations above VWAP", "B: price 2 or more deviations below VWAP"]
    assert a.check(T(0), s) == [] and a.check(T(-5), s) == []


def test_alert_text_has_no_advice_words():
    assert all(banned(t) == [] for t in TEXT.values())


def test_missing_values_never_fire():
    rows = [{"symbol": "A", "spike": float("nan"), "range_ratio": None, "vwap_z": float("nan"), "rvol": pd.NA}]
    assert Alerts().check(T(0), rows) == []


def test_a_stock_absent_for_one_bar_does_not_fire_again():
    a = Alerts()
    on = [{"symbol": "A", "rvol": 2.5}]
    assert a.check(T(0), on) == ["A: volume so far at least twice its usual pace"]
    assert a.check(T(5), [{"symbol": "B", "rvol": 1.0}]) == [] and a.check(T(10), on) == []


def test_seeding_after_a_restart_is_silent_and_a_duplicate_row_fires_once():
    a = Alerts()
    on = [{"symbol": "A", "vwap_z": 3.0}]
    assert a.seed(T(0), on) is None and a.check(T(5), on) == []
    assert len(Alerts().check(T(0), on + on)) == 1
