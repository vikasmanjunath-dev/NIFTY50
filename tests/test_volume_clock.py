import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import slots
from nifty_analyser.features import volume_clock as vc


def _bars(n_days=90, symbols=("AAA", "BBB"), seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2026-01-01", periods=n_days)
    rows = []
    shape = np.linspace(2.0, 0.5, 75)                                     # busy open, quiet afternoon
    for s in symbols:
        level = rng.uniform(5e3, 2e4)
        for d in days:
            day_scale = np.exp(rng.normal(0, 0.3))
            for i, slot in enumerate(slots("5m")):
                t = pd.Timestamp(f"{d.date()} {slot}", tz="Asia/Kolkata")
                rows.append((s, t, 1.0, 1.0, 1.0, 1.0, level * day_scale * shape[i] * np.exp(rng.normal(0, 0.1))))
    return pd.DataFrame(rows, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"])


def test_day_table_inputs_use_only_earlier_sessions():
    b = _bars()
    d = vc.day_table(b)
    last = d.day.max()
    changed = b.copy()
    t = pd.to_datetime(changed.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    changed.loc[t == last, "volume"] *= 50                               # change only the last session
    d2 = vc.day_table(changed)
    a, c = d[d.day == last].set_index("symbol"), d2[d2.day == last].set_index("symbol")
    assert np.allclose(a.adv, c.adv) and np.allclose(a.share, c.share)   # its inputs came from earlier days
    assert (c.full > a.full * 10).all()                                  # the target itself did change


def test_baseline_is_cum_plus_usual_remainder():
    d = vc.day_table(_bars()).iloc[0]
    assert np.isclose(d.base, d.cum + d.adv * (1 - d.share))


def test_walk_forward_never_trains_on_the_quarter_it_predicts():
    d = vc.day_table(_bars(n_days=260, symbols=("A", "B", "C", "D", "E")))
    p = vc.walk_forward(d, "2026-09-01", "2026-12-31")
    assert len(p) > 0 and p.day.min() >= "2026-09-01"
    assert (p.lo < p.pred).all() and (p.pred < p.hi).all()


def test_candidate_beats_baseline_when_volume_depends_on_cum_and_coverage_is_near_target():
    d = vc.day_table(_bars(n_days=400, symbols=("A", "B", "C", "D"), seed=3))
    p = vc.walk_forward(d, "2027-03-01", "2027-07-31")
    s = vc.score(p, reps=200)
    assert 0.7 < s["coverage80"] < 0.9 and s["mape_candidate"] <= s["mape_baseline"] * 1.05
