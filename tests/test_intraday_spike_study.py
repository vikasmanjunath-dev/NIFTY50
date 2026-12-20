import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval import intraday_spike_study as ss
from nifty_analyser.features import intraday_spikes as sp
from nifty_analyser.features.intraday_volume import profile

SLOTS = ss.SLOTS


def world(n_sym=40, n_days=36, seed=0, plant=True):
    """Lognormal volumes; on a share of bars volume is x15 (a spike). With `plant`, the bar after a spike has twice the usual range."""
    rng = np.random.default_rng(seed)
    rows = []
    for s in range(n_sym):
        for d in range(n_days):
            t = pd.date_range(pd.Timestamp("2026-09-01", tz=IST) + pd.Timedelta(days=d, hours=9, minutes=15), periods=75, freq="5min")
            vol = np.exp(rng.normal(8, 0.3, 75))
            rg = np.exp(rng.normal(np.log(0.5), 0.2, 75))
            hit = rng.random(75) < 0.03
            vol[hit] *= 15
            if plant:
                rg[1:][hit[:-1]] *= 2.0
            c = 100 + rng.normal(0, 0.1, 75)
            rows.append(pd.DataFrame({"symbol": f"S{s}", "event_time": t, "open": c, "high": c + rg / 2, "low": c - rg / 2, "close": c, "volume": vol}))
    return pd.concat(rows, ignore_index=True)


def test_fast_flags_equal_the_per_day_profile_functions():
    bars = world(n_sym=6, n_days=25, seed=1)
    tab = ss.spike_table(bars, {})
    d = 22
    day = sorted(pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d").unique())[d]
    dd = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    cur, prior = bars[dd == day], bars[dd < day]
    fl = sp.flags(cur, profile(prior, day), sp.median_range(prior, day))
    fl["slot"] = pd.to_datetime(fl.event_time).dt.tz_convert(IST).dt.strftime("%H:%M")
    fl["slot"] = fl.slot.map({s: i for i, s in enumerate(SLOTS)})
    mine = tab[tab.d == d].set_index(["symbol", "slot"])
    ref = fl[(fl.slot >= 1) & (fl.slot < ss.LAST_BODY)].set_index(["symbol", "slot"]).reindex(mine.index)
    assert len(mine) > 300 and (ref.spike.astype(bool).to_numpy() == mine.spike.to_numpy()).all() and (ref.absorption.astype(bool).to_numpy() == mine.absorption.to_numpy()).all()
    assert mine.spike.sum() > 0


def test_flags_on_earlier_sessions_do_not_depend_on_later_ones():
    bars = world(n_sym=5, n_days=30, seed=2)
    a = ss.spike_table(bars, {})
    day = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    late = day == sorted(day.unique())[-1]
    b2 = bars.copy(); b2.loc[late, "volume"] *= 50
    b = ss.spike_table(b2, {})
    last = a.d.max()
    pd.testing.assert_frame_equal(a[a.d < last][["symbol", "d", "slot", "spike", "absorption", "y"]].reset_index(drop=True), b[b.d < last][["symbol", "d", "slot", "spike", "absorption", "y"]].reset_index(drop=True))


def test_planted_expansion_is_found_and_null_world_has_no_discovery():
    tab = ss.spike_table(world(n_sym=60, n_days=45, seed=3), {f"S{i}": "nifty50" for i in range(60)})
    cells, meta = ss.grid(tab, n_perm=300, n_boot=200)
    pooled = {r["group"]: r for r in meta["pooled"]}
    assert pooled["spike"]["mean_excess_log"] > 0.3 and pooled["spike"]["ci95"][0] > 0.3
    assert meta["discoveries"] > 0
    null = ss.spike_table(world(n_sym=60, n_days=45, seed=4, plant=False), {f"S{i}": "nifty50" for i in range(60)})
    c0, m0 = ss.grid(null, n_perm=300, n_boot=200)
    assert m0["discoveries"] == 0 and abs(next(r for r in m0["pooled"] if r["group"] == "spike")["mean_excess_log"]) < 0.1


def test_small_cells_are_E0_and_every_cell_is_published():
    tab = ss.spike_table(world(n_sym=8, n_days=30, seed=5), {})
    cells, meta = ss.grid(tab, n_perm=100, n_boot=100)
    assert meta["cells"] == len(cells) == 45 and all(c["class"] == "E0" for c in cells if c["stocks"] < 30)


def test_own_range_control_keeps_a_planted_effect_that_is_not_clustering():
    tab = ss.spike_table(world(n_sym=60, n_days=45, seed=6), {})
    c = ss.own_range_control(tab, n_boot=200)
    assert c["spike"]["mean_excess_log"] > 0.3 and c["spike"]["ci95"][0] > 0.3
