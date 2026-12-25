"""A calibrated loss quantile passes; one twice too narrow fails (T-225)."""
import numpy as np
import pandas as pd
from scipy.stats import norm

from nifty_analyser.eval.var_backtest import block_interval, christoffersen, daily_returns, kupiec, pinball, shortfall_ratio

RNG = np.random.default_rng(1)
R = RNG.normal(size=20000)
Q = np.full(R.size, norm.ppf(0.05))
ES = np.full(R.size, -norm.pdf(norm.ppf(0.05)) / 0.05)


def test_the_true_quantile_passes_and_a_narrow_one_fails():
    assert kupiec(R < Q) > 0.05 and kupiec(R < Q / 2) < 1e-6
    assert pinball(R, Q) < pinball(R, Q / 2) and pinball(R, Q) < pinball(R, Q * 2)
    assert abs(shortfall_ratio(R, Q, ES) - 1) < 0.05 and shortfall_ratio(R, Q, ES / 2) > 1.8


def test_clustered_breaches_are_caught():
    clustered = np.repeat(RNG.random(400) < 0.05, 10)
    assert christoffersen(clustered) < 1e-6 and christoffersen(R < Q) > 0.01
    assert christoffersen(np.zeros(100)) == 1.0 and kupiec(np.zeros(100)) < 0.01


def test_block_interval_widens_with_clustering():
    iid = (RNG.random(1000) < 0.05).astype(float)
    runs = np.repeat((RNG.random(50) < 0.05).astype(float), 20)
    width = lambda x: np.subtract(*block_interval(x)[::-1])
    assert width(runs) > width(iid)


def test_interval_contains_the_mean_when_events_sit_at_the_edge():
    x = np.zeros(230)
    x[:12] = 1.0                      # all the breaches in the first days of the window
    lo, hi = block_interval(x, level=0.90)
    assert lo <= x.mean() <= hi


def test_a_stray_session_does_not_blank_the_following_year():
    days = pd.bdate_range("2025-01-01", periods=300)
    px = pd.DataFrame(np.exp(np.cumsum(RNG.normal(0, 0.01, (300, 4)), axis=0)), index=days, columns=list("ABCD"))
    px.iloc[50, 1:] = np.nan                       # only one name has this session
    r = daily_returns(px)
    assert days[50] not in r.index and r.iloc[1:].notna().all().all()
    assert np.isclose(r.loc[days[51], "A"], np.log(px.A.iloc[51] / px.A.iloc[49]))
