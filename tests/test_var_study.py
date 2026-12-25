"""The loss study uses only earlier rows, scores every method on the same days, and stays out of the holdout (T-226)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("var_study", Path(__file__).resolve().parents[1] / "scripts" / "run_var_study.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)


def returns(n=900, names=4, seed=0):
    days = pd.bdate_range("2022-01-03", periods=n)
    return pd.DataFrame(np.random.default_rng(seed).normal(0, 0.01, (n, names)), index=days, columns=list("ABCD")[:names])


def test_changing_the_future_never_changes_an_earlier_quantile():
    a = returns()
    b = a.copy()
    cut = 700
    b.iloc[cut:] *= 5
    for horizon in (1, 5):
        _, qa = study.quantiles(a, horizon)
        _, qb = study.quantiles(b, horizon)
        for name in qa:
            pd.testing.assert_frame_equal(qa[name].iloc[:cut + 1], qb[name].iloc[:cut + 1], obj=f"{name} h={horizon}")


def test_the_target_is_the_next_horizon_days():
    r = returns(400, 1)
    target, _ = study.quantiles(r, 5)
    assert np.isclose(target.iloc[10, 0], r.iloc[10:15, 0].sum())


def test_a_calibrated_method_meets_the_rate_on_simulated_returns():
    r = returns(1200, 4)
    out = study.judge(*study.quantiles(r, 1))
    assert 0.035 < out["ewma_normal"]["development"]["breach_rate"] < 0.065
    assert not out[study.BASELINE]["adopt"]


def test_the_holdout_is_never_loaded():
    assert study.HOLDOUT == "2025-12-16" and all(hi < study.HOLDOUT for _, hi in study.WINDOWS.values())
    assert "event_time < pd.Timestamp(HOLDOUT" in Path(study.__file__).read_text()
