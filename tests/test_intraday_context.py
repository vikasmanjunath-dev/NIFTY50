import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval import intraday_context_grid as cg
from nifty_analyser.eval import lookahead
from nifty_analyser.features import intraday_context as ic


def session(closes, highs=None, lows=None, vols=None, sym="S", day=0):
    n = len(closes)
    c = np.asarray(closes, float)
    t = pd.date_range(pd.Timestamp("2026-09-01", tz=IST) + pd.Timedelta(days=day, hours=9, minutes=15), periods=n, freq="5min")
    return pd.DataFrame({"symbol": sym, "event_time": t, "open": np.r_[c[0], c[:-1]], "high": c + 0.1 if highs is None else highs,
                         "low": c - 0.1 if lows is None else lows, "close": c, "volume": 100.0 if vols is None else vols})


def test_day_high_needs_six_bars_and_vwap_side_follows_price():
    up = session(np.linspace(100, 110, 20))
    c = ic.context(up)
    assert not c.day_high.iloc[:6].any() and c.day_high.iloc[6:].all() and not c.day_low.any()
    assert c.above_vwap.iloc[1:].all() and not c.below_vwap.any()
    c2 = ic.context(session(np.linspace(110, 100, 20)))
    assert c2.day_low.iloc[6:].all() and c2.below_vwap.iloc[1:].all() and not c2.day_high.any()


def test_trend_up_after_twenty_bars_of_rise_and_down_after_fall():
    c = ic.context(session(np.linspace(100, 130, 40)))
    assert not c.trend_up.iloc[:19].any() and c.trend_up.iloc[25:].all() and not c.trend_down.any()
    assert ic.context(session(np.linspace(130, 100, 40))).trend_down.iloc[25:].all()


def test_vol_spike_uses_earlier_sessions_only():
    rng = np.random.default_rng(0)
    rows = []
    for d in range(30):
        v = np.exp(rng.normal(8, 0.3, 75))
        if d == 25:
            v[10] *= 40
        rows.append(session(100 + np.cumsum(rng.normal(0, 0.05, 75)), vols=v, day=d))
    bars = pd.concat(rows, ignore_index=True)
    c = ic.context(bars)
    hit = np.flatnonzero(c.vol_spike.to_numpy())
    assert 25 * 75 + 10 in hit and not c.vol_spike.iloc[:20 * 75].any()


def test_no_context_depends_on_later_bars():
    rng = np.random.default_rng(1)
    bars = pd.concat([session(100 + np.cumsum(rng.normal(0, 0.1, 75)), vols=np.exp(rng.normal(8, 0.3, 75)), sym=f"S{s}", day=d) for s in range(3) for d in range(26)], ignore_index=True)
    la = lookahead.truncation_check(lambda b: pd.concat([b[["symbol", "event_time"]], ic.context(b).astype(float)], axis=1), bars, cuts=6)
    assert la["ok"] and la["rows_compared"] > 1000


def grid_world(seed=0):
    """Bucket-1 bars only. Context A has a drift for every bar (no pattern effect); a pattern effect exists only inside context B."""
    rng = np.random.default_rng(seed)
    n_sym, n_day, n_bar = 50, 40, 10
    idx = pd.MultiIndex.from_product([range(n_sym), range(n_day), range(n_bar)]).to_frame(index=False)
    n = len(idx)
    A, pat = rng.random(n) < 0.3, rng.random(n) < 0.08
    B = (rng.random(n) < 0.4) & ~A
    r = rng.normal(0, 0.001, n) + 0.001 * A + 0.003 * (pat & B)
    prep = pd.DataFrame({"symbol": "S" + idx[0].astype(str), "dcode": idx[1], "bucket": 1, "segment": "nifty50", "tercile": 0, "r": r, "usable": True})
    ctx = pd.DataFrame({c: False for c in ic.CONTEXTS}, index=prep.index)
    ctx["above_vwap"], ctx["below_vwap"], ctx["vol_spike"] = A, B, True
    flags = pd.DataFrame({"hammer": pat}, index=prep.index)
    return prep, flags, ctx, pd.Series(0.0002, index=prep.symbol.unique())


def test_context_matched_baseline_ignores_context_drift_and_finds_effect_inside_context():
    prep, flags, ctx, cost = grid_world()
    cells, meta = cg.run(prep, flags, ctx, cost, n_perm=300, n_boot=200)
    cl = {c["context"]: c["class"] for c in cells if c["n"] >= 100}
    assert cl["above_vwap"] == "E1"                      # drifting context, no pattern effect: not a discovery
    assert cl["below_vwap"] == "E2" and meta["discoveries"] >= 1
    assert meta["cells"] == 7 * 15 and len({(c["context"], c["bucket"], c["segment"]) for c in cells}) == 7 * 15


def test_context_alone_reports_the_drift_with_an_interval():
    prep, flags, ctx, cost = grid_world(seed=2)
    row = {r["context"]: r for r in cg.context_alone(prep, ctx, n_boot=200)}
    assert row["above_vwap"]["mean_excess_bps"] > 5 and row["above_vwap"]["ci95_bps"][0] > 5
