import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import slots
from nifty_analyser.features import intraday_state as st

TAGS = pd.DataFrame({"symbol": ["AAA", "BBB"], "segment": "large", "group": "nifty50", "sector": ["X", "Y"], "liquidity": "high"})


def _bars(days, seed=0):
    rng = np.random.default_rng(seed)
    rows = []
    for s, p0 in (("AAA", 100.0), ("BBB", 50.0)):
        price = p0
        for d in days:
            for i, slot in enumerate(slots("5m")):
                t = pd.Timestamp(f"{d} {slot}", tz="Asia/Kolkata")
                o = price
                price = o * (1 + rng.normal(0, 0.002))
                rows.append((s, t, o, max(o, price) * 1.0005, min(o, price) * 0.9995, price, float(rng.integers(500, 1500) * (2 if i < 10 else 1))))
    return pd.DataFrame(rows, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"])


DAYS = [d.strftime("%Y-%m-%d") for d in pd.bdate_range("2026-11-02", periods=25)]


def _setup():
    b = _bars(DAYS)
    day = DAYS[-1]
    d = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    return b[d < day], b[d == day], day


def test_values_match_a_hand_calculation():
    hist, today, day = _setup()
    ctx = st.prepare(hist, day, TAGS)
    asof = pd.Timestamp(f"{day} 09:35", tz="Asia/Kolkata")                       # bars 09:15, 09:20, 09:25, 09:30 are complete
    s = st.snapshot(ctx, today, asof).set_index("symbol")
    a = today[today.symbol == "AAA"].iloc[:4]
    tp = (a.high + a.low + a.close) / 3
    assert s.loc["AAA", "bars_today"] == 4
    assert np.isclose(s.loc["AAA", "last_close"], a.close.iloc[-1]) and np.isclose(s.loc["AAA", "open"], a.open.iloc[0])
    assert np.isclose(s.loc["AAA", "vwap"], (tp * a.volume).sum() / a.volume.sum())
    assert np.isclose(s.loc["AAA", "day_high"], a.high.max()) and np.isclose(s.loc["AAA", "day_low"], a.low.min())
    assert np.isclose(s.loc["AAA", "pos_in_range"], (a.close.iloc[-1] - a.low.min()) / (a.high.max() - a.low.min()))
    prev = hist[hist.symbol == "AAA"].sort_values("event_time").close.iloc[-1]
    assert np.isclose(s.loc["AAA", "ret"], a.close.iloc[-1] / prev - 1)
    assert s.loc["AAA", "cum_volume"] == a.volume.iloc[1:].sum() and s.loc["AAA", "segment"] == "large" and not s.loc["AAA", "stale"]


def test_bars_after_asof_change_nothing():
    hist, today, day = _setup()
    ctx = st.prepare(hist, day, TAGS)
    asof = pd.Timestamp(f"{day} 11:00", tz="Asia/Kolkata")
    full = st.snapshot(ctx, today, asof)
    cut = today[pd.to_datetime(today.event_time).dt.tz_convert("Asia/Kolkata") + pd.Timedelta(minutes=5) <= asof]
    pd.testing.assert_frame_equal(full, st.snapshot(ctx, cut, asof))
    changed = today.copy()
    late = pd.to_datetime(changed.event_time).dt.tz_convert("Asia/Kolkata") + pd.Timedelta(minutes=5) > asof
    changed.loc[late, ["open", "high", "low", "close"]] *= 3
    pd.testing.assert_frame_equal(full, st.snapshot(ctx, changed, asof))


def test_a_bar_still_forming_is_not_used():
    hist, today, day = _setup()
    ctx = st.prepare(hist, day, TAGS)
    s = st.snapshot(ctx, today, pd.Timestamp(f"{day} 09:33", tz="Asia/Kolkata"))      # the 09:30 bar ends 09:35: still open
    assert (s.bars_today == 3).all()


def test_prepare_uses_only_earlier_sessions():
    hist, today, day = _setup()
    a = st.prepare(hist, day, TAGS)
    b = st.prepare(pd.concat([hist, today.assign(volume=1e9)]), day, TAGS)
    pd.testing.assert_series_equal(a.adv, b.adv)
    pd.testing.assert_frame_equal(a.cum_share, b.cum_share)


def test_a_name_whose_last_bar_is_old_is_marked_stale():
    hist, today, day = _setup()
    today = today[~((today.symbol == "BBB") & (pd.to_datetime(today.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%H:%M") >= "09:30"))]
    s = st.snapshot(st.prepare(hist, day, TAGS), today, pd.Timestamp(f"{day} 10:00", tz="Asia/Kolkata")).set_index("symbol")
    assert bool(s.loc["BBB", "stale"]) and not bool(s.loc["AAA", "stale"]) and s.loc["BBB", "stale_minutes"] > 10


def test_volume_pace_is_one_when_today_matches_the_usual_profile():
    hist, today, day = _setup()
    ctx = st.prepare(hist, day, TAGS)
    s = st.snapshot(ctx, today, pd.Timestamp(f"{day} 10:00", tz="Asia/Kolkata")).set_index("symbol")
    assert 0.5 < s.loc["AAA", "rvol"] < 1.5 and s.loc["AAA", "proj_volume"] > s.loc["AAA", "cum_volume"]


def test_hist_sessions_counts_the_sessions_behind_the_usual_volume_share():
    hist, today, day = _setup()
    d = pd.to_datetime(hist.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    hist = hist[~((hist.symbol == "BBB") & (d < DAYS[14]))]                     # BBB has 10 earlier sessions, AAA has 24
    ctx = st.prepare(hist, day, TAGS)
    s = st.snapshot(ctx, today, pd.Timestamp(f"{day} 10:00", tz="Asia/Kolkata")).set_index("symbol")
    assert (s.loc["AAA", "hist_sessions"], s.loc["BBB", "hist_sessions"]) == (24, 10)


def test_volume_pace_does_not_depend_on_the_opening_bar_volume():
    hist, today, day = _setup()
    def opening(b, value):
        t = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata")
        return b.assign(volume=b.volume.where(t.dt.strftime("%H:%M") != "09:15", value))
    ctx = st.prepare(opening(hist, 0), day, TAGS)
    asof = pd.Timestamp(f"{day} 10:00", tz="Asia/Kolkata")
    a, b = st.snapshot(ctx, opening(today, 10**7), asof), st.snapshot(ctx, opening(today, 0), asof)
    for col in ("cum_volume", "rvol", "proj_volume"):
        np.testing.assert_allclose(a[col], b[col])
    first = st.snapshot(ctx, opening(today, 10**7), pd.Timestamp(f"{day} 09:20", tz="Asia/Kolkata"))
    assert first.rvol.isna().all() and first.proj_volume.isna().all()                        # only the opening bar: nothing comparable yet, not 0x
