"""The 500-name loss study picks on development, gates on confirm and opens the holdout only for a pass (T-302)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("run_var_study", ROOT / "scripts" / "run_var_study.py")
study = importlib.util.module_from_spec(spec)
spec.loader.exec_module(study)
DAYS = pd.bdate_range("2020-01-01", "2026-12-24")


def returns(holdout_scale=1.0, seed=1):
    rng = np.random.default_rng(seed)                      # names share a market move, as real ones do
    values = 0.016 * rng.standard_normal((len(DAYS), 1)) + 0.012 * rng.standard_normal((len(DAYS), 20))
    values[DAYS >= study.HOLDOUT] *= holdout_scale
    return pd.DataFrame(values, index=DAYS, columns=[f"S{i}" for i in range(20)])


def test_a_stable_series_passes_and_a_later_jump_in_volatility_does_not_reach_confirm():
    calm, rough = study.judge_segment(returns(), 1), study.judge_segment(returns(holdout_scale=4.0), 1)
    assert calm["passes_confirm"] and calm["show"]
    assert (rough["method"], rough["confirm"]) == (calm["method"], calm["confirm"])
    assert rough["holdout"]["breach_rate"] > calm["holdout"]["breach_rate"] and not rough["show"]


def test_the_holdout_stays_closed_when_confirm_fails():
    r = returns()
    r[(r.index >= study.CONFIRM) & (r.index < study.HOLDOUT)] *= 4
    cell = study.judge_segment(r, 1)
    assert not cell["passes_confirm"] and cell["holdout"] is None and not cell["show"]


def test_quarantined_days_are_blank():
    days = pd.bdate_range("2025-01-01", periods=5, tz="Asia/Kolkata")
    bars = pd.DataFrame({"symbol": "A", "event_time": days, "close": [100.0, 101, 140, 102, 103], "suspect": [False, False, True, False, False]})
    r = study.returns_500(bars)["A"]
    assert np.isnan(r.iloc[2]) and r.notna().sum() == 3
