import numpy as np
import pandas as pd

from nifty_analyser.eval import intraday_range_clock as rc

TZ = "Asia/Kolkata"


def world(n_sym=40, n_days=46, seed=0, day_effect=True):
    """5-minute bars where each session has its own volatility multiplier (known only through the range so far) and a daily frame."""
    rng = np.random.default_rng(seed)
    rows, drows = [], []
    for s in range(n_sym):
        base = 0.0008 * (1 + 0.5 * (s % 3))
        pc = 100.0
        for d in range(n_days):
            mult = np.exp(rng.normal(0, 0.5)) if day_effect else 1.0
            ret = rng.normal(0, base * mult, 75)
            c = pc * np.exp(np.cumsum(ret))
            o = np.r_[pc, c[:-1]]
            h, l = np.maximum(o, c) * (1 + abs(rng.normal(0, base * mult / 2, 75))), np.minimum(o, c) * (1 - abs(rng.normal(0, base * mult / 2, 75)))
            t = pd.date_range(pd.Timestamp("2026-09-01", tz=TZ) + pd.Timedelta(days=d, hours=9, minutes=15), periods=75, freq="5min")
            rows.append(pd.DataFrame({"symbol": f"S{s}", "event_time": t, "open": o, "high": h, "low": l, "close": c, "volume": 1000}))
            drows.append({"symbol": f"S{s}", "event_time": pd.Timestamp("2026-09-01", tz=TZ) + pd.Timedelta(days=d), "high": h.max(), "low": l.min(), "close": c[-1], "prev_close": pc})
            pc = c[-1]
    return pd.concat(rows, ignore_index=True), pd.DataFrame(drows)


def test_snapshot_target_is_remaining_range_over_close_and_atr():
    bars, daily = world(n_sym=2, n_days=20)
    t = rc.snapshot_table(bars, daily, {})
    r = t[(t.symbol == "S0") & (t.snap == 0)].iloc[-1]
    b = bars[(bars.symbol == "S0")]
    day = b[pd.to_datetime(b.event_time).dt.tz_convert(TZ).dt.strftime("%Y-%m-%d") == r.day]
    i = rc.SLOTS.index("10:30")
    rem = day.high.iloc[i:rc.SLOTS.index("15:10") + 1].max() - day.low.iloc[i:rc.SLOTS.index("15:10") + 1].min()
    assert np.isclose(r.y, rem / day.close.iloc[i - 1] / r.atr)
    assert t.groupby("symbol").dcode.min().ge(0).all() and set(t.snap) == {0, 1, 2}


def test_atr_uses_only_earlier_sessions():
    _, daily = world(n_sym=1, n_days=30)
    a = rc.atr_table(daily)
    d2 = daily.copy(); d2.loc[d2.index[-1], "high"] *= 3            # change the last session only
    b = rc.atr_table(d2)
    assert np.isclose(a.iloc[-1], b.iloc[-1]) and np.isnan(a.iloc[0])


def test_pinball_known_values():
    assert np.isclose(rc.pinball([1.0], np.array([[1.0, 1.0, 1.0]]))[0], 0.0)
    assert np.isclose(rc.pinball([2.0], np.array([[1.0, 1.0, 1.0]]))[0], (0.1 + 0.5 + 0.9) / 3)


def test_candidate_gain_where_the_baselines_cannot_see_and_strict_two_snapshot_line():
    bars, daily = world()
    seg = {f"S{s}": "nifty50" for s in range(40)}
    tab = rc.snapshot_table(bars, daily, seg)
    test = rc.walk_forward(tab, first_test=30, step=5, cal=8)
    ev = rc.evaluate(test)
    pooled = {c["snapshot"]: c for c in ev["cells"] if c["segment"] == "all"}
    assert pooled["10:30"]["gain_pc"]["gain"] > 0.03 and pooled["10:30"]["gain_pc"]["ci95"][0] > 0     # the range so far reveals the session's volatility
    assert not ev["pass_dev_line"]["pc"]                                                                 # by 13:00 the EWMA knows it too: the line needs both snapshots
    assert all(0.7 <= pooled[s]["coverage_80"]["pcc"] <= 0.9 for s in pooled)


def test_no_gain_claimed_without_a_state():
    bars, daily = world(day_effect=False, seed=3)
    tab = rc.snapshot_table(bars, daily, {f"S{s}": "other" for s in range(40)})
    ev = rc.evaluate(rc.walk_forward(tab, first_test=30, step=5, cal=8))
    assert not ev["pass_dev_line"]["pc"]
