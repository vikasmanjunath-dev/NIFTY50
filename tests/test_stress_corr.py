"""Names that only move together on bad days show a higher stress correlation, with day counts (T-274)."""
from pathlib import Path

import numpy as np
import pandas as pd

from nifty_analyser.features.quant.stress_corr import overlap, split_matrices
from nifty_analyser.ops.wording import banned


def test_overlap_that_appears_only_under_stress():
    rng = np.random.default_rng(0)
    market = pd.Series(rng.normal(0, 0.01, 750))
    bad = market <= market.quantile(0.1)
    shared = rng.normal(0, 0.03, 750) * bad
    r = pd.DataFrame({n: rng.normal(0, 0.01, 750) + shared for n in "AB"})
    out = overlap(["A", "B", "Z"], split_matrices(r, market))
    assert out["stress"] > 0.6 > 0.2 > out["calm"] and out["stress_days"] + out["calm_days"] == 750 and out["stress_days"] == 75
    assert overlap(["A"], split_matrices(r, market)) is None and overlap(["A", "B"], {}) is None


def test_wording():
    assert banned((Path(__file__).resolve().parents[1] / "nifty_analyser/features/quant/stress_corr.py").read_text()) == []
