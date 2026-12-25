"""Beta is recovered from data with a known slope, and shrinking helps when true betas are all near one (T-227)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("beta_study", Path(__file__).resolve().parents[1] / "scripts" / "run_beta_study.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)


def data(n=1500, slopes=(0.5, 1.0, 1.5), noise=0.01, seed=0):
    rng = np.random.default_rng(seed)
    days = pd.bdate_range("2019-01-01", periods=n)
    m = pd.Series(rng.normal(0, 0.01, n), index=days)
    x = pd.DataFrame({f"s{i}": s * m + rng.normal(0, noise, n) for i, s in enumerate(slopes)}, index=days)
    return x, m


def test_known_slopes_are_recovered_with_and_without_weights():
    x, m = data(noise=0.0)
    for guess in b.estimates(x.tail(250), m.tail(250)).values():
        assert np.ptp(guess.to_numpy()) > 0.6
    assert np.allclose(b.beta(x, m), [0.5, 1.0, 1.5]) and np.allclose(b.estimates(x, m)["ewma"], [0.5, 1.0, 1.5])


def test_shrinking_toward_one_wins_when_every_true_beta_is_one():
    x, m = data(slopes=(1.0,) * 12, noise=0.03)
    out = b.study(x, m)
    assert out["shrunk"]["development"]["rmse"] < out[b.BASELINE]["development"]["rmse"]


def test_a_noisy_name_counts_as_too_wide():
    x, m = data(slopes=(1.0, 1.0), noise=0.01)
    x["s1"] += np.random.default_rng(3).normal(0, 0.2, len(x))
    assert b.wide_share(x, m) == 0.5
