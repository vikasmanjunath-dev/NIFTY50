import numpy as np
import pandas as pd
import pytest

from nifty_analyser.features.intraday_patterns import ATR_BARS, PATTERNS, detect


def frame(rows, symbol="X", day="2026-12-01"):
    """Warm-up bars with range 10 (so the yardstick is 10), then the given (o, h, l, c) rows, all in one session."""
    warm = [(100, 105, 95, 100)] * ATR_BARS
    allrows = warm + list(rows)
    t = pd.date_range(f"{day} 09:15", periods=len(allrows), freq="5min", tz="Asia/Kolkata")
    return pd.DataFrame(allrows, columns=["open", "high", "low", "close"]).assign(symbol=symbol, event_time=t, volume=1000)


def last(rows, name):
    f = detect(frame(rows))
    return bool(f[name].iloc[-1])


# (pattern, rows that must flag it on the last bar, rows that must not). Yardstick = 10.
CASES = {
    "doji": ([(100, 106, 94, 100.5)], [(100, 106, 94, 104)]),
    "dragonfly_doji": ([(100, 100.4, 92, 100.2)], [(100, 106, 94, 100.5)]),
    "hammer": ([(100, 100.2, 90, 101.5)], [(100, 106, 94, 104)]),
    "shooting_star": ([(100, 110, 99.8, 98.5)], [(100, 106, 94, 104)]),
    "bull_marubozu": ([(100, 109, 100, 109)], [(100, 109, 99, 108)]),
    "bear_marubozu": ([(109, 109, 100, 100)], [(109, 110, 99, 100)]),
    "bull_engulfing": ([(104, 105, 98, 99), (98, 107, 97, 106)], [(104, 105, 98, 99), (98, 103, 97, 100)]),
    "bear_engulfing": ([(98, 105, 97, 104), (105, 106, 95, 96)], [(98, 105, 97, 104), (103, 104, 98, 99)]),
    "bull_harami": ([(108, 109, 98, 99), (101, 105, 100, 104)], [(108, 109, 98, 99), (95, 105, 94, 110)]),
    "bear_harami": ([(99, 109, 98, 108), (106, 107, 102, 103)], [(99, 109, 98, 108), (112, 113, 95, 96)]),
    "piercing": ([(108, 109, 98, 99), (98, 108, 97, 104)], [(108, 109, 98, 99), (98, 104, 97, 102)]),
    "dark_cloud": ([(99, 109, 98, 108), (109, 110, 99, 103)], [(99, 109, 98, 108), (109, 110, 99, 105)]),
    "morning_star": ([(108, 109, 98, 99), (97, 99, 95, 98), (98, 108, 97, 106)], [(108, 109, 98, 99), (97, 99, 95, 98), (98, 103, 97, 101)]),
    "evening_star": ([(99, 109, 98, 108), (110, 112, 109, 109), (109, 110, 99, 100)], [(99, 109, 98, 108), (110, 112, 109, 109), (109, 110, 105, 107)]),
    "three_soldiers": ([(100, 106, 99, 105), (103, 109, 102, 108), (106, 112, 105, 111)], [(100, 106, 99, 105), (103, 109, 102, 108), (106, 118, 105, 111)]),
    "three_crows": ([(111, 112, 105, 106), (108, 109, 102, 103), (105, 106, 99, 100)], [(111, 112, 105, 106), (108, 109, 102, 103), (110, 111, 100, 100)]),
    "inside_bar": ([(100, 108, 92, 100), (100, 104, 96, 101)], [(100, 108, 92, 100), (100, 109, 96, 101)]),
    "outside_bar": ([(100, 104, 96, 100), (100, 108, 92, 101)], [(100, 104, 96, 100), (100, 108, 97, 101)]),
    "nr4": ([(100, 109, 91, 100), (100, 108, 92, 100), (100, 107, 93, 100), (100, 104, 98, 100)], [(100, 109, 91, 100), (100, 108, 92, 100), (100, 107, 93, 100), (100, 108, 93, 100)]),
    "nr7": ([(100, 110, 90, 100)] + [(100, 109 - i, 91 + i, 100) for i in range(5)] + [(100, 101, 99, 100)],
            [(100, 110, 90, 100)] + [(100, 109 - i, 91 + i, 100) for i in range(5)] + [(100, 106, 94, 100)]),
}


def test_every_pattern_has_a_positive_and_a_negative_fixture():
    assert set(CASES) == set(PATTERNS) and len(PATTERNS) == 20


@pytest.mark.parametrize("name", PATTERNS)
def test_positive_and_negative(name):
    yes, no = CASES[name]
    assert last(yes, name), f"{name} should flag"
    assert not last(no, name), f"{name} should not flag"


def test_no_flags_without_a_full_yardstick():
    f = detect(frame([(100, 100.2, 90, 101.5)]).iloc[ATR_BARS - 1:])
    assert not f[["hammer", "doji", "bull_marubozu"]].any().any()


def test_patterns_never_span_two_sessions():
    a, b = frame([(104, 105, 98, 99)], day="2026-12-01"), frame([], day="2026-12-02")
    b = pd.concat([b.iloc[:0], pd.DataFrame([(98, 107, 97, 106, "X", pd.Timestamp("2026-12-02 09:15", tz="Asia/Kolkata"), 1000)], columns=b.columns)])
    f = detect(pd.concat([a, b], ignore_index=True))
    assert not f["bull_engulfing"].iloc[-1]          # the first bar of a day has no earlier bar in its session


def test_truncation_invariance_no_look_ahead():
    rng = np.random.default_rng(3)
    o = 100 + rng.normal(0, 1, 120).cumsum() * 0.2
    c = o + rng.normal(0, 1.2, 120)
    bars = pd.DataFrame({"open": o, "close": c, "high": np.maximum(o, c) + rng.uniform(0, 1.5, 120), "low": np.minimum(o, c) - rng.uniform(0, 1.5, 120), "volume": 1,
                         "symbol": "X", "event_time": pd.date_range("2026-12-01 09:15", periods=120, freq="5min", tz="Asia/Kolkata")})
    full = detect(bars)
    for cut in (40, 77, 100):
        pd.testing.assert_frame_equal(detect(bars.iloc[:cut]), full.iloc[:cut])
