import numpy as np
import pandas as pd

from nifty_analyser.features import intraday_alignment as al


def _bars(step, n, slope, start="2026-12-17 09:15"):
    t = pd.date_range(start, periods=n, freq=f"{step}min", tz="Asia/Kolkata")
    return pd.DataFrame({"event_time": t, "close": 100 + slope * np.arange(n)})


def test_state_is_up_down_or_mixed():
    assert al.state(pd.Series(100 + np.arange(40.0))) == 1 and al.state(pd.Series(100 - np.arange(40.0))) == -1
    flat_then_dip = pd.Series([100.0] * 39 + [99.9])
    assert al.state(flat_then_dip) in (0, -1) and al.state(pd.Series([100.0] * 5)) == 0   # too short -> 0


def test_alignment_score_averages_the_timeframes_and_flags_agreement():
    asof = pd.Timestamp("2026-12-17 12:00", tz="Asia/Kolkata")
    up = {"3m": _bars(3, 60, 1), "5m": _bars(5, 36, 1), "15m": _bars(15, 12 + 14, 1)}
    r = al.alignment(up, asof)
    assert r["states"]["3m"] == 1 and r["score"] <= 1.0
    mixed = {"3m": _bars(3, 60, 1), "5m": _bars(5, 36, -1)}
    m = al.alignment(mixed, asof)
    assert m["score"] == 0.0 and m["agree"] is False


def test_forming_bar_is_never_read():
    asof = pd.Timestamp("2026-12-17 09:30", tz="Asia/Kolkata")
    d = al.completed(_bars(5, 10, 1), "5m", asof)
    assert d.event_time.max() == pd.Timestamp("2026-12-17 09:25", tz="Asia/Kolkata")   # the 09:30 bar is still forming at 09:30
