import numpy as np
import pandas as pd

from nifty_analyser.features import intraday_trend as t

TZ = "Asia/Kolkata"


def bars(closes, minutes, start="2026-12-01 09:15", symbol="X"):
    c = np.asarray(closes, float)
    return pd.DataFrame({"symbol": symbol, "event_time": pd.date_range(start, periods=len(c), freq=f"{minutes}min", tz=TZ), "close": c, "open": c, "high": c, "low": c, "volume": 1})


def test_state_up_down_flat_and_warmup():
    up = t.trend_state(bars(np.arange(60) * 1.0 + 100, 5), 5)["state"]
    assert up.iloc[:19].isna().all() and (up.iloc[25:] == 1).all()
    assert (t.trend_state(bars(200 - np.arange(60) * 1.0, 5), 5)["state"].iloc[25:] == -1).all()
    assert (t.trend_state(bars([100.0] * 60, 5), 5)["state"].iloc[25:] == 0).all()


def test_done_is_start_plus_interval():
    s = t.trend_state(bars([1.0] * 3, 15), 15)
    assert s["done"].iloc[0] == pd.Timestamp("2026-12-01 09:30", tz=TZ)


def stack(n5=120, flip_at=None):
    """5m and 15m series over the same span, both rising, so every state is +1 once warmed up."""
    c5 = 100 + np.arange(n5) * 0.5
    c15 = 100 + np.arange(n5 // 3) * 1.5
    if flip_at is not None:                       # the 15m bar that starts at index flip_at collapses
        c15[flip_at:] = 50
    return bars(c5, 5), bars(c15, 15)


def test_alignment_all_up_and_class():
    b5, b15 = stack()
    d = pd.DataFrame({"symbol": "X", "event_time": pd.date_range("2026-10-01", periods=40, freq="D", tz=TZ), "close": 100 + np.arange(40) * 1.0})
    a = t.alignment(b5, 5, {"15m": b15}, d)
    assert a["n_tf"].iloc[-1] == 3 and a["score"].iloc[-1] == 1.0 and a["cls"].iloc[-1] == "up"
    assert a["cls"].iloc[:5].isna().all()          # warm-up: fewer than three states


def test_two_timeframes_give_no_score():
    b5, b15 = stack()
    assert t.alignment(b5, 5, {"15m": b15})["score"].isna().all()


def test_higher_bar_used_only_once_complete():
    b5, b15 = stack(n5=120, flip_at=30)            # 15m bar 30 starts at index 30*15min = 450 min after open
    d = pd.DataFrame({"symbol": "X", "event_time": pd.date_range("2026-10-01", periods=40, freq="D", tz=TZ), "close": 100 + np.arange(40) * 1.0})
    a = t.alignment(b5, 5, {"15m": b15}, d).set_index("event_time")
    start = b15["event_time"].iloc[30]
    # inside the collapsing 15m bar (still forming) the 15m state is still the previous bar's: +1
    inside = a.loc[start : start + pd.Timedelta(minutes=5), "s_15m"]
    after = a.loc[start + pd.Timedelta(minutes=10) :, "s_15m"]
    assert (inside == 1).all() and after.iloc[0] != 1


def test_truncation_invariance():
    b5, b15 = stack()
    d = pd.DataFrame({"symbol": "X", "event_time": pd.date_range("2026-10-01", periods=40, freq="D", tz=TZ), "close": 100 + np.arange(40) * 1.0})
    full = t.alignment(b5, 5, {"15m": b15}, d)
    for cut in (50, 77, 100):
        cutoff = b5["event_time"].iloc[cut - 1]
        part = t.alignment(b5.iloc[:cut], 5, {"15m": b15[b15["event_time"] + pd.Timedelta(minutes=15) <= cutoff + pd.Timedelta(minutes=5)]}, d)
        pd.testing.assert_frame_equal(part, full.iloc[:cut].reset_index(drop=True))
