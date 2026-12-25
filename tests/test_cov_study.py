"""Mix volatility matches hand calculation, the level correction uses the past only, and a good method is adopted (T-228)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from nifty_analyser.eval.mix_risk import correlation, past_multiplier, random_mixes, sigmas

spec = importlib.util.spec_from_file_location("cov_study", Path(__file__).resolve().parents[1] / "scripts" / "run_cov_study.py")
cov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cov)


def test_two_names_by_hand_and_mixes_are_repeatable():
    s = sigmas(np.array([[1.0, 1.0]]), np.array([0.2, 0.4]), np.array([[1.0, 0.5], [0.5, 1.0]]))
    assert np.isclose(s[0], np.sqrt(0.01 + 0.04 + 0.02))
    a = random_mixes(30, 50)
    assert np.array_equal(a, random_mixes(30, 50)) and a.sum(axis=1).min() >= 5 and a.sum(axis=1).max() <= 15


def test_every_method_gives_a_correlation_matrix():
    x = np.random.default_rng(0).normal(size=(250, 4))
    for kind in ("sample", "ewma", "factor"):
        c = correlation(x, kind, np.array(["a", "a", "b", "b"]))
        assert np.allclose(c, c.T) and np.allclose(np.diag(c), 1) and np.linalg.eigvalsh(c).min() > -1e-9


def test_the_correction_ignores_outcomes_not_yet_known():
    z = pd.Series(np.ones(300), index=pd.bdate_range("2024-01-01", periods=300))
    later = z.copy()
    later.iloc[200:] = 100
    pd.testing.assert_series_equal(past_multiplier(z, 5).iloc[:205], past_multiplier(later, 5).iloc[:205])


def test_understated_volatility_is_corrected_and_adopted():
    rng = np.random.default_rng(1)
    days = pd.bdate_range("2023-01-02", periods=4000)
    market = rng.normal(0, 0.008, len(days))
    r = pd.DataFrame({f"s{i}": market + rng.normal(0, 0.008, len(days)) for i in range(30)}, index=days)
    vol = pd.DataFrame(0.016 * np.sqrt(5) * 0.6, index=days, columns=r.columns)        # true / forecast volatility is about 1.18
    out = cov.judge(cov.per_date(r, vol, {}, mixes=50), {"confirm": ("2024-06-01", "2038-12-31")})
    assert out[cov.BASELINE]["confirm"]["std_z"] > 1.12
    assert 0.9 < out["ewma"]["confirm"]["std_z"] < 1.1 and out["ewma"]["adopt"]
