import numpy as np
import pandas as pd

from nifty_analyser.eval import intraday_day_type as dt

TZ = "Asia/Kolkata"


def world(n_sym=40, n_days=60, seed=0):
    """Each stock-day has a hidden type that shows in its first 30 minutes: trend days open with a drift that persists, reversal days open with a drift that
    flips, range days have no drift. Day-level volatility also varies, so first-30-minute variance predicts the rest of the day."""
    rng = np.random.default_rng(seed)
    rows, drows = [], []
    for s in range(n_sym):
        pc = 100.0
        for d in range(n_days):
            kind, vol = rng.integers(0, 3), 0.0007 * np.exp(rng.normal(0, 0.4))
            drift = np.zeros(75)
            if kind == 1:
                drift[:6], drift[6:72] = 0.0012, 0.0004
            elif kind == 2:
                drift[:6], drift[6:72] = 0.0012, -0.0005
            c = pc * np.exp(np.cumsum(rng.normal(0, vol, 75) + drift))
            o = np.r_[pc * (1 + rng.normal(0, 0.002)), c[:-1]]
            h, l = np.maximum(o, c) * 1.0004, np.minimum(o, c) * 0.9996
            t = pd.date_range(pd.Timestamp("2026-09-01", tz=TZ) + pd.Timedelta(days=d, hours=9, minutes=15), periods=75, freq="5min")
            rows.append(pd.DataFrame({"symbol": f"S{s}", "event_time": t, "open": o, "high": h, "low": l, "close": c, "volume": 1000.0 * (1 + kind)}))
            drows.append({"symbol": f"S{s}", "event_time": pd.Timestamp("2026-09-01", tz=TZ) + pd.Timedelta(days=d), "high": h.max(), "low": l.min(), "close": c[-1], "prev_close": pc})
            pc = c[-1]
    return pd.concat(rows, ignore_index=True), pd.DataFrame(drows)


def test_label_on_hand_built_sessions():
    t0, rng = pd.Timestamp("2026-09-01", tz=TZ), np.random.default_rng(0)
    rows, drows = [], []
    for name, mid, end in (("rev", 101.0, 99.0), ("trend", 101.0, 103.0), ("range", 100.05, 100.0)):
        for d in range(15):
            if d < 14:
                c = 100 + np.cumsum(rng.normal(0, 0.05, 75)); c += 100 - c[-1]
            else:
                c = np.r_[np.linspace(100, mid, 6), np.linspace(mid, end, 66), np.full(3, end)]
            o = np.r_[100.0, c[:-1]]
            t = pd.date_range(t0 + pd.Timedelta(days=d, hours=9, minutes=15), periods=75, freq="5min")
            rows.append(pd.DataFrame({"symbol": name, "event_time": t, "open": o, "high": np.maximum(o, c) + .01, "low": np.minimum(o, c) - .01, "close": c, "volume": 1.0}))
            drows.append({"symbol": name, "event_time": t0 + pd.Timedelta(days=d), "high": 101.0, "low": 99.0, "close": 100.0, "prev_close": 100.0})
        drows += [{"symbol": name, "event_time": t0 - pd.Timedelta(days=k), "high": 101.0, "low": 99.0, "close": 100.0, "prev_close": 100.0} for k in range(1, 21)]
    tab = dt.day_table(pd.concat(rows, ignore_index=True), pd.DataFrame(drows), {})
    last = tab[tab.dcode == tab.dcode.max()].set_index("symbol").label
    assert last.to_dict() == {"rev": 2, "trend": 1, "range": 0}


def test_inputs_use_only_the_first_six_bars():
    bars, daily = world(n_sym=3, n_days=40)
    a = dt.day_table(bars, daily, {})
    b2 = bars.copy()
    b2["_i"] = b2.groupby(["symbol", pd.to_datetime(b2.event_time).dt.date]).cumcount()
    late = b2["_i"] >= 6
    b2.loc[late, ["open", "high", "low", "close"]] *= 1.0                       # leave prices, then change only late volume and the late path
    b2.loc[b2["_i"] >= 20, "close"] *= 1.01
    b = dt.day_table(b2.drop(columns="_i"), daily, {})
    m = a.merge(b, on=["symbol", "day"], suffixes=("", "_b"))
    for c in ("abs_m", "abs_gap", "gap_dir", "or_w", "er30", "vol30", "rv30"):
        assert np.allclose(m[c], m[f"{c}_b"], equal_nan=True), c
    assert not np.allclose(m.rv_rest, m.rv_rest_b)


def test_models_find_planted_day_types_and_har_beats_history():
    bars, daily = world()
    tab = dt.day_table(bars, daily, {f"S{s}": "nifty50" for s in range(40)})
    ev = dt.evaluate(dt.walk_forward(tab, first_test=30, step=5))
    p = next(c for c in ev["cells"] if c["segment"] == "all")
    assert p["brier_gain"]["pl"]["gain"] > 0.03 and p["brier_gain"]["pl"]["ci95"][0] > 0
    assert p["auc"]["pl"]["reversal"]["auc"] > 0.6 and p["har"]["gain"]["gain"] > 0.03
    assert ev["pass_dev_line"]["day_type_lgbm"] and ev["pass_dev_line"]["har_rv"]


def test_no_gain_claimed_from_noise():
    rng = np.random.default_rng(5)
    bars, daily = world(n_sym=30, n_days=70, seed=7)
    tab = dt.day_table(bars, daily, {})
    tab["label"] = rng.integers(0, 3, len(tab))                                 # labels unrelated to the inputs
    ev = dt.evaluate(dt.walk_forward(tab, first_test=30, step=5))
    assert not ev["pass_dev_line"]["day_type_lgbm"] and not ev["pass_dev_line"]["day_type_logit"]
