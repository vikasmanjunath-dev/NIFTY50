import numpy as np
import pandas as pd

from nifty_analyser.features import intraday_vwap as w


def _bars(rows, symbol="AAA", day="2026-12-14"):
    t = pd.date_range(f"{day} 09:15", periods=len(rows), freq="5min", tz="Asia/Kolkata")
    return pd.DataFrame({"symbol": symbol, "event_time": t, "high": [r[0] for r in rows], "low": [r[1] for r in rows],
                         "close": [r[2] for r in rows], "volume": [r[3] for r in rows]})


def test_session_vwap_matches_a_hand_calculation():
    b = _bars([(12, 8, 10, 100), (15, 9, 12, 300), (21, 15, 18, 200)])      # typical prices 10, 12, 18
    v = w.session_vwap(b)
    assert np.allclose(v, [10.0, (10 * 100 + 12 * 300) / 400, (10 * 100 + 12 * 300 + 18 * 200) / 600])


def test_vwap_is_nan_until_the_first_traded_bar():
    v = w.session_vwap(_bars([(10, 10, 10, 0), (11, 11, 11, 50)]))
    assert np.isnan(v.iloc[0]) and v.iloc[1] == 11.0


def test_a_new_session_restarts_the_sum():
    b = pd.concat([_bars([(10, 10, 10, 100)], day="2026-12-14"), _bars([(20, 20, 20, 100)], day="2026-12-15")], ignore_index=True)
    assert list(w.session_vwap(b)) == [10.0, 20.0]


def test_no_value_depends_on_later_bars():
    rows = [(12, 8, 10, 100), (15, 9, 12, 300), (21, 15, 18, 200), (30, 20, 25, 500)]
    assert np.allclose(w.session_vwap(_bars(rows[:3])), w.session_vwap(_bars(rows)).iloc[:3])


def test_anchored_vwap_restarts_at_the_anchor_and_is_nan_before_it():
    b = _bars([(10, 10, 10, 100), (20, 20, 20, 100), (30, 30, 30, 100)])
    a = w.anchored_vwap(b, pd.Series([False, True, False], index=b.index))
    assert np.isnan(a.iloc[0]) and a.iloc[1] == 20.0 and a.iloc[2] == 25.0


def test_bands_sit_one_weighted_sd_either_side():
    b = _bars([(10, 10, 10, 100), (20, 20, 20, 100)])                       # vwap 15, variance 25 -> sd 5
    out = w.bands(b, ks=(1.0,)).iloc[1]
    assert out.vwap == 15.0 and np.isclose(out.sd, 5.0) and np.isclose(out.up_1, 20.0) and np.isclose(out.dn_1, 10.0)
    assert w.bands(b).iloc[0].sd == 0.0


def test_ou_half_life_recovers_a_known_phi_and_ignores_session_boundaries():
    rng = np.random.default_rng(0)
    phi, n, days = 0.8, 75, 60
    dev, ses = [], []
    for d in range(days):
        x = rng.normal(scale=1 / np.sqrt(1 - phi ** 2))
        for _ in range(n):
            x = phi * x + rng.normal()
            dev.append(x); ses.append(d)
    hl = w.ou_half_life(pd.Series(dev), pd.Series(ses))
    assert abs(hl - np.log(2) / -np.log(phi)) < 0.5                        # true half-life 3.11 bars


def test_ou_half_life_is_nan_without_reversion():
    rng = np.random.default_rng(1)
    walk = pd.Series(np.cumsum(rng.normal(size=400)) + 0)
    alt = pd.Series([1.0, -1.0] * 200)
    assert np.isnan(w.ou_half_life(alt, pd.Series([0] * 400)))
    assert np.isnan(w.ou_half_life(pd.Series([1.0] * 10), pd.Series([0] * 10)))
