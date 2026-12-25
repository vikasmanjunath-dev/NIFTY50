"""Known kept and broken claims are told apart, and thin records stay "not yet" (T-255)."""
import numpy as np
import pandas as pd

from nifty_analyser.eval.promises import judge, rate, volatility_claims


def dates(n):
    return [f"d{i:03d}" for i in range(n)]


def graded(n, inside_rate, gap, late=False, h=5):
    rng = np.random.default_rng(0)
    rows = 40
    d = np.repeat(dates(n), rows)
    y = (rng.random(n * rows) < 0.5 + gap).astype(int)
    return pd.DataFrame({"date": d, "horizon": h, "y": y, "prob": 0.5, "inside": (rng.random(n * rows) < inside_rate).astype(float), "late": late})


def test_kept_broken_and_not_yet():
    good = volatility_claims(graded(120, 0.90, 0.0))
    bad = volatility_claims(graded(120, 0.75, 0.15))
    assert [c["state"] for c in good] == ["kept", "kept"] and rate(good) == 1.0
    assert [c["state"] for c in bad] == ["broken", "broken"] and rate(bad) == 0.0
    thin = volatility_claims(graded(10, 0.90, 0.0))
    assert all(c["state"] == "not_yet" and c["observed"] is None for c in thin) and rate(thin) is None


def test_late_records_never_count():
    assert all(c["state"] == "not_yet" and c["n_dates"] == 0 for c in volatility_claims(graded(120, 0.9, 0.0, late=True)))


def test_dates_without_a_range_are_skipped():
    s = pd.Series([0.9] * 8 + [np.nan] * 4, index=dates(12))
    assert judge("x", s, 0.9)["n_dates"] == 8
