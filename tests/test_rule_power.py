"""Verdict-rule odds are computed from the data given, and behave as the statistics require (T-346)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

spec = importlib.util.spec_from_file_location("rule_power", Path(__file__).resolve().parents[1] / "scripts" / "study" / "rule_power.py")
rp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rp)


def test_timely_odds_fall_as_misses_rise():
    good, bad = rp.timely_odds(0.0), rp.timely_odds(0.10)
    assert set(good.values()) == {1.0}
    assert all(bad[k] < good[k] for k in good)


def test_a_perfect_forecast_always_passes_and_a_reversed_one_never():
    d = pd.DataFrame({"event_time": np.repeat(np.arange(100), 2), "y": [0, 1] * 100})
    assert rp.auc_odds(d.assign(p=d.y), 20)["p_at_least_0.65"] == 1.0
    assert rp.auc_odds(d.assign(p=1 - d.y), 20)["p_below_0.55"] == 1.0


def test_longer_windows_narrow_the_breach_band():
    rng = np.random.default_rng(0)
    series = [(rng.random(3000) < 0.05).astype(float) for _ in range(20)]
    short, long = rp.breach_band(series, 40), rp.breach_band(series, 500)
    assert long["q95"] - long["q05"] < short["q95"] - short["q05"]
