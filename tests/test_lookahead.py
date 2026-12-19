import numpy as np
import pandas as pd

from nifty_analyser.eval.lookahead import truncation_check
from nifty_analyser.features import intraday_patterns as pat
from nifty_analyser.features import intraday_vwap as vw


def _bars(symbols=("AAA", "BBB"), days=("2026-12-14", "2026-12-15"), n=30, seed=0):
    rng = np.random.default_rng(seed)
    parts = []
    for s in symbols:
        price = 100.0
        for d in days:
            t = pd.date_range(f"{d} 09:15", periods=n, freq="5min", tz="Asia/Kolkata")
            o = price * np.cumprod(1 + rng.normal(0, 0.003, n))
            c = o * (1 + rng.normal(0, 0.002, n))
            h, l = np.maximum(o, c) * 1.001, np.minimum(o, c) * 0.999
            parts.append(pd.DataFrame({"symbol": s, "event_time": t, "open": o, "high": h, "low": l, "close": c, "volume": rng.integers(100, 1000, n)}))
            price = c[-1]
    return pd.concat(parts, ignore_index=True)


def _anchored(b):
    slot = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%H:%M")
    return vw.anchored_vwap(b, slot == "09:45")


def test_session_vwap_has_no_look_ahead():
    r = truncation_check(vw.session_vwap, _bars())
    assert r["ok"] and r["rows_compared"] > 0


def test_bands_have_no_look_ahead():
    assert truncation_check(vw.bands, _bars())["ok"]


def test_anchored_vwap_has_no_look_ahead():
    assert truncation_check(_anchored, _bars())["ok"]


def test_candlestick_detectors_have_no_look_ahead():
    r = truncation_check(pat.detect, _bars(n=40))
    assert r["ok"], r


def test_a_planted_centered_average_is_caught():
    leak = lambda b: b.groupby("symbol").close.transform(lambda s: s.rolling(5, center=True, min_periods=1).mean())
    r = truncation_check(leak, _bars())
    assert not r["ok"] and r["mismatches"] > 0 and r["first_mismatch"]["column"] == "value"


def test_a_planted_session_close_is_caught():
    day = lambda b: pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    leak = lambda b: b.groupby([b.symbol, day(b)]).close.transform("last")
    assert not truncation_check(leak, _bars())["ok"]
