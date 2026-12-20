import numpy as np
import pandas as pd

from nifty_analyser.eval import intraday_opening_study as st
from nifty_analyser.features import intraday_opening as op

TZ = "Asia/Kolkata"
N_PRIOR = 20


def session(closes, highs=None, lows=None, opens=None, prev_close=100.0, sym="S0"):
    """Prior 20 sessions of daily bars (ATR about 2%) plus one 5m session built from the given per-bar closes (padded flat to 75 bars)."""
    n = 75
    c = np.r_[closes, np.full(n - len(closes), closes[-1])].astype(float)
    o = np.r_[c[0] if opens is None else opens[0], c[:-1]] if opens is None else np.r_[opens, c[len(opens):]]
    h = np.maximum(o, c) + 0.1 if highs is None else np.r_[highs, np.maximum(o, c)[len(highs):] + 0.1]
    l = np.minimum(o, c) - 0.1 if lows is None else np.r_[lows, np.minimum(o, c)[len(lows):] - 0.1]
    d0 = pd.Timestamp("2026-09-01", tz=TZ)
    t = pd.date_range(d0 + pd.Timedelta(days=N_PRIOR, hours=9, minutes=15), periods=n, freq="5min")
    bars = pd.DataFrame({"symbol": sym, "event_time": t, "open": o, "high": h, "low": l, "close": c, "volume": 1000.0})
    daily = pd.DataFrame([{"symbol": sym, "event_time": d0 + pd.Timedelta(days=d), "high": 101.0, "low": 99.0, "close": 100.0, "prev_close": 100.0} for d in range(N_PRIOR)]
                         + [{"symbol": sym, "event_time": d0 + pd.Timedelta(days=N_PRIOR), "high": h.max(), "low": l.min(), "close": c[-1], "prev_close": prev_close}])
    return bars, daily


def flag_at(flags, name):
    return list(np.flatnonzero(flags[name].to_numpy()))


def test_break_fail_retest_up_and_gap_flags_at_hand_computed_bars():
    # first three bars range 99..101; bar 3 closes 102 (break up), bar 4 closes 100.5 (back inside: fail at 4), bar 5 dips to 100.9 and closes 102 (retest at 5)
    closes = [100, 100, 100, 102, 100.5, 102, 102]
    highs = [101, 100.5, 100.5, 102.2, 101.5, 102.3, 102.3]
    lows = [99.5, 99, 99.5, 101.5, 100.3, 100.9, 101.8]
    bars, daily = session(closes, highs, lows, opens=[100, 100, 100, 100, 102, 100.5, 102], prev_close=97.0)
    f, s = op.events(bars, daily)
    assert flag_at(f, "or15_break_up") == [3] and flag_at(f, "or15_fail_up") == [4] and flag_at(f, "or15_retest_up") == [5]
    assert flag_at(f, "or15_break_down") == [] and flag_at(f, "or30_break_up") == [] or flag_at(f, "or30_break_up")[0] > 5
    r = s.iloc[0]
    assert r.or15_up_t == 3 and r.or15_up_fail and r.or15_up_retest and r.or15_down_t == -1
    assert r.gap_atr > 0.5 and flag_at(f, "gap_up_0920") == [1] and not f["gap_down_0920"].any()
    assert not r.gap_filled                                         # price never trades back to 97


def test_gap_down_flagged_and_filled_when_price_returns_to_previous_close():
    closes = [100] * 6 + [103] * 69
    highs = [100.2] * 6 + [103.2] * 69
    lows = [99.8] * 6 + [102.8] * 69
    bars, daily = session(closes, highs, lows, prev_close=103.0)
    f, s = op.events(bars, daily)
    assert flag_at(f, "gap_down_0920") == [1] and s.iloc[0].gap_filled and s.iloc[0].gap_fill_t == 6


def test_flags_never_depend_on_later_bars():
    rng = np.random.default_rng(1)
    closes = 100 + np.cumsum(rng.normal(0, 0.4, 75))
    bars, daily = session(closes, prev_close=99.0)
    full, _ = op.events(bars, daily)
    for cut in (4, 8, 20, 40):
        part, _ = op.events(bars.iloc[:cut], daily)
        pd.testing.assert_frame_equal(part, full.iloc[:cut])


def test_describe_shares_sum_to_one_and_gap_buckets_cover_all_sessions():
    rng = np.random.default_rng(2)
    parts_b, parts_d = [], []
    for k in range(60):
        closes = 100 + np.cumsum(rng.normal(0, 0.35, 75))
        b, d = session(closes, prev_close=100 + rng.normal(0, 1.2), sym=f"S{k}")
        parts_b.append(b); parts_d.append(d)
    f, s = op.events(pd.concat(parts_b, ignore_index=True), pd.concat(parts_d, ignore_index=True))
    out = st.describe(s, {})
    sh = out["or"]["OR15"]["share"]
    assert abs(sum(sh[k]["rate"] for k in sh) - 1) < 1e-9 and out["sessions"] == 60
    assert sum(g["n"] for g in out["gap"]) <= 60 and all(0 <= g["rate"] <= 1 for g in out["gap"] if g["n"])
