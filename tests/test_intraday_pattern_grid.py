import numpy as np
import pandas as pd

from nifty_analyser.eval import intraday_pattern_grid as g

TZ = "Asia/Kolkata"


def market(seed=0, n_sym=60, n_days=30, planted=None, drift=0.001):
    """Random-walk 5-minute bars. `planted(symbol_idx, day_idx, bar_idx) -> bool` adds `drift` to each of the next three bars' returns,
    so a flagged bar is followed by a +3*drift three-bar move."""
    rng = np.random.default_rng(seed)
    rows, flag = [], []
    for s in range(n_sym):
        for dd in range(n_days):
            ret = rng.normal(0, 0.0015, 75)
            f = np.array([bool(planted(s, dd, i)) if planted else False for i in range(75)])
            for i in np.flatnonzero(f):
                ret[i + 1:i + 4] += drift
            c = 100 * np.exp(np.cumsum(ret))
            o = np.r_[100.0, c[:-1]]
            t = pd.date_range(pd.Timestamp("2026-10-01", tz=TZ) + pd.Timedelta(days=dd, hours=9, minutes=15), periods=75, freq="5min")
            rows.append(pd.DataFrame({"symbol": f"S{s}", "event_time": t, "open": o, "high": np.maximum(o, c) * 1.0004, "low": np.minimum(o, c) * 0.9996, "close": c, "volume": 1000}))
            flag.append(f)
    return pd.concat(rows, ignore_index=True), np.concatenate(flag)


def run(bars, flags_by_name, n_perm=300):
    prep = g.prepare(bars, 5, {})
    flags = pd.DataFrame(flags_by_name, index=bars.index).reindex(prep.index)
    cost = pd.Series(0.0, index=bars.symbol.unique())
    return g.grid(prep, flags, cost, "5m", n_perm=n_perm, n_boot=200)


def test_prepare_exit_is_three_bars_later_and_skips_closing_slots():
    bars, _ = market(n_sym=1, n_days=1)
    p = g.prepare(bars, 5, {"S0": "nifty50"})
    c = bars.close.to_numpy()
    assert np.isclose(p.r.iloc[10], c[13] / c[10] - 1)
    assert p.r.iloc[-1] != p.r.iloc[-1] and p.slot.iloc[-4:].tolist() == ["15:10", "15:15", "15:20", "15:25"]
    assert np.isnan(p.r.iloc[-6:-1]).all()                # signals 15:00 to 15:10 would exit in the closing slots
    assert not np.isnan(p.r.iloc[-7])                     # 14:55 signal exits at the 15:10 bar
    bars2 = bars.drop(index=13)                           # a missing exit bar breaks the pair; the next bar is not substituted
    assert np.isnan(g.prepare(bars2, 5, {}).r.loc[10])


def test_null_flags_give_no_discoveries_and_cells_are_all_published():
    bars, _ = market(seed=1)
    rng = np.random.default_rng(5)
    cells, meta = run(bars, {f"p{i}": rng.random(len(bars)) < 0.05 for i in range(3)})
    assert meta["cells"] == len(cells) == 3 * len(g.BUCKETS) * len(g.SEGMENTS)
    assert meta["eligible"] > 0 and meta["discoveries"] == 0
    assert all("n" in c and "class" in c for c in cells)


def test_planted_effect_is_found_and_net_interval_is_above_zero():
    pl = lambda s, d, i: 10 <= i < 20 and (s * 7 + d * 3 + i) % 11 == 0      # about 9% of bars in the 10:05-11:00 stretch
    bars, flag = market(seed=2, planted=pl, drift=0.001)
    rng = np.random.default_rng(6)
    cells, meta = run(bars, {"planted": flag, "noise": rng.random(len(bars)) < 0.05})
    hit = [c for c in cells if c["pattern"] == "planted" and c["class"] == "E2"]
    assert hit and all(c["favoured"] == "long" and c["net_favoured_interval_above_zero"] for c in hit)
    assert not [c for c in cells if c["pattern"] == "noise" and c["class"] == "E2"]


def test_small_cells_are_e0_and_keep_their_n():
    bars, _ = market(seed=3, n_sym=10, n_days=5)
    cells, meta = run(bars, {"p": np.random.default_rng(1).random(len(bars)) < 0.3})
    assert meta["eligible"] == 0 and all(c["class"] == "E0" for c in cells)


def test_pattern_direction_and_auc():
    flags = pd.DataFrame({"hammer": [True, False, True, False], "shooting_star": [False, True, True, False], "doji": [False, False, False, True]})
    flags = flags.reindex(columns=[*g.BULL, *g.BEAR, "doji"], fill_value=False).assign(hammer=[True, False, True, False], shooting_star=[False, True, True, False])
    assert g.pattern_direction(flags).tolist() == [1, -1, 0, 0]
    rng = np.random.default_rng(0)
    days = np.repeat(np.arange(40), 50)
    r = rng.normal(0, 1, days.size)
    perfect = g.auc_ci(np.where(r > 0, 1, -1), r > 0, r < 0, days)
    chance = g.auc_ci(rng.choice([-1, 1], days.size), r > 0, r < 0, days)
    assert perfect["auc"] == 1.0 and chance["ci95"][0] < 0.5 < chance["ci95"][1] and chance["p"] > 0.05


def test_gate_never_renders_and_flags_a_real_edge_only_as_e2():
    rng = np.random.default_rng(2)
    n = 6000
    days, syms = np.repeat(np.arange(60), 100), rng.integers(0, 50, n)
    r = rng.normal(0, 0.002, n)
    edge = np.where(rng.random(n) < 0.7, np.where(r > 0, 1, -1), rng.choice([-1, 1], n))     # direction partly knows the sign
    null = rng.choice([-1, 1], n)
    cost = np.full(n, 0.0005)
    t = g.gate([g.direction_test("edge", edge, r, cost, days, syms), g.direction_test("null", null, r, cost, days, syms), g.direction_test("tiny", edge[:50], r[:50], cost[:50], days[:50], syms[:50])])
    by = {x["test"]: x for x in t}
    assert by["edge"]["class"] == "E2" and by["null"]["class"] == "E1" and by["tiny"]["class"] == "E0"
    assert by["edge"]["wrong_way"] is False
    assert not any(x["rendered"] for x in t)
