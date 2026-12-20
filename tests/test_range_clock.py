import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import slots
from nifty_analyser.features import range_clock as rc


def _bars(n_days=120, symbols=("A", "B", "C"), seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2026-01-01", periods=n_days)
    rows = []
    for s in symbols:
        base = rng.uniform(0.004, 0.01)
        for d in days:
            vol = base * np.exp(rng.normal(0, 0.3))
            price, hi_lo = 100.0, []
            for slot in slots("5m"):
                t = pd.Timestamp(f"{d.date()} {slot}", tz="Asia/Kolkata")
                o = price
                price = o * (1 + rng.normal(0, vol / 6))
                rows.append((s, t, o, max(o, price) * (1 + abs(rng.normal(0, vol / 20))), min(o, price) * (1 - abs(rng.normal(0, vol / 20))), price, 100))
    return pd.DataFrame(rows, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"])


def test_remaining_range_matches_a_hand_count():
    t = pd.date_range("2026-12-14 09:15", periods=75, freq="5min", tz="Asia/Kolkata")
    hi = np.full(75, 101.0); lo = np.full(75, 99.0); hi[40] = 105.0; lo[45] = 96.0          # after 10:30 (slot 15 onward)
    hi[3] = 120.0                                                                            # before the cut: only in sofar
    b = pd.DataFrame({"symbol": "A", "event_time": t, "open": 100.0, "high": hi, "low": lo, "close": 100.0, "volume": 1})
    days = pd.bdate_range("2026-11-02", periods=30)
    prior = pd.concat([b.assign(event_time=b.event_time.apply(lambda x: x.replace(year=d.year, month=d.month, day=d.day))) for d in days], ignore_index=True)
    d = rc.day_table(pd.concat([prior, b], ignore_index=True), "10:30")
    r = d[d.day == "2026-12-14"].iloc[0]
    assert np.isclose(r.remaining, (105.0 - 96.0) / 100.0) and np.isclose(r.sofar, (120.0 - 99.0) / 100.0)


def test_atr_and_ewma_use_earlier_days_only():
    b = _bars(n_days=60)
    d = rc.day_table(b, "10:30")
    last = d.day.max()
    t = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    c = b.copy(); c.loc[t == last, "high"] *= 3
    d2 = rc.day_table(c, "10:30")
    a, e = d[d.day == last].set_index("symbol"), d2[d2.day == last].set_index("symbol")
    assert np.allclose(a.atr, e.atr) and np.allclose(a.ewma, e.ewma) and (e.remaining > a.remaining).all()


def test_pinball_is_asymmetric():
    y = np.array([1.0])
    assert rc.pinball(y, np.array([0.0]), 0.9)[0] == 0.9 and np.isclose(rc.pinball(y, np.array([2.0]), 0.9)[0], 0.1)


def test_walk_forward_quantiles_are_ordered_and_scored():
    d = rc.day_table(_bars(n_days=260, symbols=("A", "B", "C", "D", "E", "F")), "10:30")
    p = rc.walk_forward(d, "2026-09-01", "2026-12-31", min_train=500)
    assert len(p) > 0 and (p["cand_0.1"] <= p["cand_0.5"]).all() and (p["cand_0.5"] <= p["cand_0.9"]).all()
    s = rc.score(p, reps=100)
    assert 0.5 < s["coverage80"] < 1.0 and s["pinball_candidate"] > 0
