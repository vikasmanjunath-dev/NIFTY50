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


DAYS10 = ["2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04", "2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10", "2026-12-11", "2026-12-14"]


def _session_bars():
    return _bars(days=DAYS10, n=75)


def _by_day(frame, cols):
    return frame[["symbol", "day"] + cols].rename(columns={"day": "event_time"})


def test_volume_clock_inputs_have_no_look_ahead():
    from nifty_analyser.features.volume_clock import day_table
    def feature(b):
        d = day_table(b, adv_days=3, share_days=4)
        last = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata")
        last = b.assign(day=last.dt.strftime("%Y-%m-%d"), slot=last.dt.strftime("%H:%M")).groupby(["symbol", "day"]).slot.max().rename("last_slot").reset_index()
        d = d.merge(last, on=["symbol", "day"])
        return _by_day(d[d.last_slot >= "10:25"], ["cum", "adv", "share", "base2"])     # the 10:30 value only exists once the window before 10:30 is complete
    r = truncation_check(feature, _session_bars(), cuts=60)
    assert r["ok"] and r["rows_compared"] > 0, r


def test_range_clock_inputs_have_no_look_ahead():
    from nifty_analyser.features.range_clock import FEATURES, day_table
    feature = lambda b: _by_day(day_table(b, "10:30", atr_days=3, half_life=2.0), ["sofar", "atr", "ewma"] + FEATURES)
    r = truncation_check(feature, _session_bars(), cuts=60)
    assert r["ok"] and r["rows_compared"] > 0, r


def test_a_planted_same_day_share_in_the_volume_clock_is_caught():
    from nifty_analyser.features.volume_clock import day_table

    def leak(b):
        d = day_table(b, adv_days=3, share_days=4)
        d["share"] = d.cum / d.full                      # today's own full-day volume: unknown at 10:30
        return _by_day(d, ["share"])
    assert not truncation_check(leak, _session_bars(), cuts=60)["ok"]


def _spike_feature(b, leak=False):
    """Spike flags as of each bar. The outcome columns (y, y3, ratio) look at later bars on purpose and are not features."""
    from nifty_analyser.eval import intraday_spike_study as ss
    days = ss._cube(b)[1]
    t = ss.spike_table(b, {}, min_prior=3, window=5)
    t["event_time"] = [pd.Timestamp(f"{days[d]} 09:15", tz="Asia/Kolkata") + pd.Timedelta(minutes=5 * k) for d, k in zip(t.d, t.slot)]
    if leak:
        t["leak"] = t.groupby(["symbol", "d"]).y.transform("mean")          # a whole-day aggregate: unknown at the bar
    return t[["symbol", "event_time", "spike", "absorption", "own"] + (["leak"] if leak else [])]


def test_spike_features_have_no_look_ahead():
    r = truncation_check(_spike_feature, _session_bars(), cuts=60)
    assert r["ok"] and r["rows_compared"] > 0, r


def test_a_planted_whole_day_aggregate_in_the_spike_table_is_caught():
    assert not truncation_check(lambda b: _spike_feature(b, leak=True), _session_bars(), cuts=60)["ok"]


def _daily_from(b):
    t = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata")
    d = b.assign(day=t.dt.normalize()).groupby(["symbol", "day"]).agg(high=("high", "max"), low=("low", "min"), close=("close", "last")).reset_index().rename(columns={"day": "event_time"})
    d["prev_close"] = d.groupby("symbol").close.shift(1)
    return d


def test_trend_state_has_no_look_ahead():
    from nifty_analyser.features import intraday_trend as tr
    for minutes in (5, 15):
        r = truncation_check(lambda b: tr.trend_state(b, minutes), _session_bars(), cuts=60)
        assert r["ok"] and r["rows_compared"] > 0, (minutes, r)


def test_opening_flags_have_no_look_ahead_even_when_the_daily_table_holds_the_current_day():
    from nifty_analyser.features import intraday_opening as op
    # the daily table is rebuilt from the cut data, so it holds a part-day row for today: a flag that used today's own high, low or close would differ
    feature = lambda b: pd.concat([b[["symbol", "event_time"]], op.events(b, _daily_from(b))[0].astype(float)], axis=1)
    r = truncation_check(feature, _session_bars(), cuts=60)
    assert r["ok"] and r["rows_compared"] > 0, r


def test_a_planted_whole_day_extreme_in_the_opening_flags_is_caught():
    from nifty_analyser.features import intraday_opening as op
    def leak(b):
        f = pd.concat([b[["symbol", "event_time"]], op.events(b, _daily_from(b))[0].astype(float)], axis=1)
        day = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
        f["leak"] = b.groupby([b.symbol, day]).high.transform("max").to_numpy()      # the day's final high: unknown mid-day
        return f
    assert not truncation_check(leak, _session_bars(), cuts=60)["ok"]


def test_day_type_inputs_and_har_pieces_have_no_look_ahead_across_sessions():
    from nifty_analyser.eval import intraday_day_type as dt
    def feature(b):
        t = dt.day_table(b, _daily_from(b), {})
        t["event_time"] = pd.to_datetime(t.day).dt.tz_localize("Asia/Kolkata")
        return t[["symbol", "event_time"] + list(dt.FEATS[:-1]) + list(dt.HAR)]
    long = _bars(days=[d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-10-05", periods=45)], n=75)   # the rolling inputs need about 20 earlier sessions
    r = truncation_check(feature, long, cuts=12)
    assert r["ok"] and r["rows_compared"] > 0, r
