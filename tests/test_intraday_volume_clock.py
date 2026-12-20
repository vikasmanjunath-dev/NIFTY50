import numpy as np
import pandas as pd

from nifty_analyser.eval import intraday_volume_clock as vc

TZ = "Asia/Kolkata"
U = 1 + 2.2 * (np.abs(np.linspace(-1, 1, 75)) ** 2)           # U-shaped intraday volume profile


def world(n_sym=40, n_days=60, seed=0):
    """Volume = stock level x market-day multiplier x stock-day multiplier x U profile x noise; the early volume reveals the day's multipliers."""
    rng = np.random.default_rng(seed)
    mkt = np.exp(rng.normal(0, 0.35, n_days))
    rows, drows = [], []
    for s in range(n_sym):
        lvl, pc = 1e5 * (1 + s % 4), 100.0
        for d in range(n_days):
            m = lvl * mkt[d] * np.exp(rng.normal(0, 0.25))
            vol = m * U * np.exp(rng.normal(0, 0.25, 75))
            ret = rng.normal(0, 0.001, 75)
            c = pc * np.exp(np.cumsum(ret)); o = np.r_[pc, c[:-1]]
            t = pd.date_range(pd.Timestamp("2026-09-01", tz=TZ) + pd.Timedelta(days=d, hours=9, minutes=15), periods=75, freq="5min")
            h, l = np.maximum(o, c) * 1.0005, np.minimum(o, c) * 0.9995
            rows.append(pd.DataFrame({"symbol": f"S{s}", "event_time": t, "open": o, "high": h, "low": l, "close": c, "volume": vol}))
            drows.append({"symbol": f"S{s}", "event_time": pd.Timestamp("2026-09-01", tz=TZ) + pd.Timedelta(days=d), "high": h.max(), "low": l.min(), "close": c[-1], "prev_close": pc})
            pc = c[-1]
    return pd.concat(rows, ignore_index=True), pd.DataFrame(drows)


def test_target_and_so_far_volume_are_sums_of_the_right_slots():
    bars, daily = world(n_sym=1, n_days=30)
    t = vc.volume_table(bars, daily, {})
    r = t[t.snap == 0].iloc[-1]
    day = bars[pd.to_datetime(bars.event_time).dt.tz_convert(TZ).dt.strftime("%Y-%m-%d") == r.day]
    j, i = vc.SLOTS.index(vc.END), vc.SLOTS.index("10:30")
    assert np.isclose(r.y, day.volume.iloc[:j + 1].sum()) and np.isclose(r.V, day.volume.iloc[:i].sum())


def test_adv_and_share_use_only_earlier_sessions():
    bars, daily = world(n_sym=1, n_days=40)
    a = vc.volume_table(bars, daily, {})
    b2 = bars.copy(); b2.loc[b2.index[-75:], "volume"] *= 50            # change only the last session
    b = vc.volume_table(b2, daily, {})
    ra, rb = a[a.snap == 0].iloc[-1], b[b.snap == 0].iloc[-1]
    assert np.isclose(ra.adv, rb.adv) and np.isclose(ra.share, rb.share) and not np.isclose(ra.y, rb.y)


def test_incomplete_sessions_are_dropped():
    bars, daily = world(n_sym=1, n_days=30)
    t_all = vc.volume_table(bars, daily, {})
    t_cut = vc.volume_table(bars.drop(index=bars.index[100]), daily, {})
    assert t_cut.day.nunique() == t_all.day.nunique() - 1


def test_candidate_beats_adv_alone_and_conformal_band_covers():
    bars, daily = world()
    tab = vc.volume_table(bars, daily, {f"S{s}": "nifty50" for s in range(40)})
    ev = vc.evaluate(vc.walk_forward(tab, first_test=30, step=5, cal=8))
    c = next(x for x in ev["cells"] if x["snapshot"] == "10:30" and x["segment"] == "all")
    assert c["mape"]["pcc"] < 0.9 * c["mape"]["pa"]                       # today's early volume matters; ADV alone cannot see it
    assert all(0.7 <= x["coverage_80"]["pcc"] <= 0.9 for x in ev["cells"] if x["segment"] == "all")
    assert set(ev["pass_dev_line"]["pcc"]) == {"coverage_75_85_each_segment", "mape_gain_10pct_interval_above_zero", "pass"}
