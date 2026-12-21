import numpy as np
import pandas as pd

from nifty_analyser.data import intraday_quality as q


def _day(symbol="AAA", day="2026-12-14", n=75, price=100.0, volume=10):
    t = pd.date_range(f"{day} 09:15", periods=n, freq="5min", tz="Asia/Kolkata")
    return pd.DataFrame({"symbol": symbol, "event_time": t, "open": price, "high": price + 1, "low": price - 1, "close": price, "volume": volume})


def test_clean_day_has_no_findings():
    r = q.report(_day(), "5m")
    assert r == {"rows": 75, "bad_ohlc": 0, "outside_session": 0, "duplicates": 0, "pairs_missing_bars": 0, "frozen_bars": 0}


def test_high_below_close_is_caught():
    b = _day(); b.loc[3, "high"] = 99.0
    assert list(q.bad_ohlc(b).index) == [3]


def test_low_above_open_is_caught():
    b = _day(); b.loc[5, "low"] = 100.5
    assert list(q.bad_ohlc(b).index) == [5]


def test_zero_price_and_negative_volume_are_caught():
    b = _day(); b.loc[1, "open"] = 0.0; b.loc[2, "volume"] = -1
    assert list(q.bad_ohlc(b).index) == [1, 2]


def test_bar_outside_the_session_is_caught():
    b = _day(n=76)                      # the 76th bar starts 15:30, after the close
    assert len(q.outside_session(b, "5m")) == 1


def test_special_session_hours_are_respected():
    b = _day(n=12)                      # a Muhurat hour 18:15 to 19:15 is not 09:15-based, so give it explicitly
    b["event_time"] = pd.date_range("2026-11-08 18:15", periods=12, freq="5min", tz="Asia/Kolkata")
    assert len(q.outside_session(b, "5m")) == 12
    assert len(q.outside_session(b, "5m", special={"2026-11-08": ("18:15", "19:15")})) == 0


def test_duplicate_bar_is_caught():
    b = pd.concat([_day(), _day().iloc[[4]]], ignore_index=True)
    assert len(q.duplicates(b)) == 2


def test_missing_bars_are_caught_and_a_full_day_is_not():
    assert len(q.missing(_day(n=75), "5m")) == 0
    assert len(q.missing(_day().drop(index=[10, 11]), "5m")) == 1


def test_frozen_run_is_caught_but_a_single_flat_bar_is_not():
    b = _day()
    b.loc[10, ["open", "high", "low", "close", "volume"]] = [100, 100, 100, 100, 0]
    assert len(q.frozen(b)) == 0
    for i in (20, 21, 22):
        b.loc[i, ["open", "high", "low", "close", "volume"]] = [100, 100, 100, 100, 0]
    assert list(q.frozen(b).index) == [20, 21, 22]


def test_kr81_ignores_the_closing_three_slots():
    full = _day()
    gappy = _day("BBB").drop(index=[72, 73, 74])        # closing slots only: still counts as complete
    broken = _day("CCC").drop(index=[5, 6, 7])          # a hole before the close: below the floor
    out = q.kr81(pd.concat([full, gappy, broken], ignore_index=True), sessions=60)
    assert out["names"] == 3 and out["names_at_floor"] == 2


def test_kr81_counts_a_new_listing_by_its_own_days_only():
    old = pd.concat([_day("OLD", f"2026-12-{d:02d}") for d in (14, 15)], ignore_index=True)
    new = _day("NEW", "2026-12-15")                                   # listed on the second session
    out = q.kr81(pd.concat([old, new], ignore_index=True), sessions=60)
    assert out["names_at_floor"] == 2 and out["names_at_floor_all_sessions"] == 1 and out["names_listed_under_all_sessions"] == 1


def test_continuity_is_small_for_a_continuous_series_and_large_for_noisy_open_and_close():
    t = pd.date_range("2026-12-14 09:15", periods=20, freq="15min", tz="Asia/Kolkata")
    px = 100 + np.cumsum(np.random.default_rng(0).normal(0, 0.05, 20))
    clean = pd.DataFrame({"symbol": "A", "event_time": t, "open": np.r_[px[0], px[:-1]], "high": px + 0.1, "low": px - 0.1, "close": px, "volume": 1})
    assert q.continuity_bps(clean, 15)["median_bps"] < 0.01
    noisy = clean.assign(close=px * (1 + np.random.default_rng(1).normal(0, 0.0015, 20)), open=np.r_[px[0], px[:-1]] * (1 + np.random.default_rng(2).normal(0, 0.0015, 20)))
    assert q.continuity_bps(noisy, 15)["median_bps"] > 5
