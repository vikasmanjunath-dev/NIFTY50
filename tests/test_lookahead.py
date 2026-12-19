import numpy as np
import pandas as pd

from nifty_analyser.eval import lookahead as la


def _bars():
    t = pd.date_range("2026-12-17 09:15", periods=60, freq="5min", tz="Asia/Kolkata")
    rng = np.random.default_rng(1)
    return pd.DataFrame({"symbol": "A", "event_time": t, "close": 100 + rng.normal(size=60).cumsum(), "volume": rng.integers(100, 1000, 60)})


def honest(b):
    b = b.sort_values("event_time")
    return b.assign(ma=b.close.rolling(5, min_periods=1).mean(), cum=b.volume.cumsum())[["symbol", "event_time", "ma", "cum"]]


def leaky(b):   # centred window and a day-wide statistic both read the future
    b = b.sort_values("event_time")
    return b.assign(ma=b.close.rolling(5, center=True, min_periods=1).mean(), cum=b.volume.cumsum())[["symbol", "event_time", "ma", "cum"]]


def test_an_honest_feature_passes_every_cut():
    r = la.check(honest, _bars(), cuts=15)
    assert r["checked"] > 0 and r["leaks"] == []


def test_a_planted_leak_is_caught():
    r = la.check(leaky, _bars(), cuts=15)
    assert r["leaks"] and {c for _, c in r["leaks"]} == {"ma"}   # only the centred window leaks; the cumulative sum is honest


def test_a_whole_day_statistic_is_caught_too():
    def day_mean(b):
        return b.assign(z=b.close - b.close.mean())[["symbol", "event_time", "z"]]
    assert la.check(day_mean, _bars(), cuts=15)["leaks"]
