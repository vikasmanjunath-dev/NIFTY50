"""The loss figure matches hand arithmetic, the fitted multiple uses ended dates only, and calibration is recognised (T-270)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from nifty_analyser.features.quant.mix import loss_figure, past_quantile

spec = importlib.util.spec_from_file_location("mixvar", Path(__file__).resolve().parents[1] / "scripts" / "run_mixvar_study.py")
mv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mv)


def test_three_stock_mix_by_hand():
    sigma = np.sqrt(0.25**2 * 0.04 * 2 + 2 * 0.25 * 0.25 * 0.04 * 0.5 + 0.5**2 * 0.16)
    out = loss_figure(sigma, 1.645, 400.0)
    assert np.isclose(out["loss"], 1 - np.exp(-1.645 * sigma)) and np.isclose(out["rupees"], 400 * out["loss"])


def test_the_fitted_multiple_ignores_outcomes_not_yet_ended():
    days = pd.bdate_range("2030-01-01", periods=150)
    z = [np.random.default_rng(i).normal(size=20) for i in range(150)]
    later = z[:120] + [v * 50 for v in z[120:]]
    a, b = past_quantile(z, days, 5), past_quantile(later, days, 5)
    pd.testing.assert_series_equal(a.iloc[:125], b.iloc[:125])
    assert a.iloc[:104].isna().all() and 1.3 < a.iloc[-1] < 2.0


def test_calibrated_data_breaches_about_one_time_in_twenty():
    rng = np.random.default_rng(0)
    days = {d: (rng.normal(0, 0.02, 200), {"ewma": np.full(200, 0.02), "sample_250": np.full(200, 0.02)})
            for d in pd.bdate_range("2022-01-03", periods=600)}
    out = mv.judge(days, ("2023-01-02", "2024-12-31"))
    assert 0.04 < out["methods"]["normal"]["breach_rate"] < 0.06 and out["adopted"] in ("normal", "student5", "past_quantile")
