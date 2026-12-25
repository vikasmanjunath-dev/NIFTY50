"""The index range study sees nothing later than the row it forecasts from (T-324)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "study"))
import run_index_range as study


def fake(n=900):
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2019-01-01", periods=n)
    close = 10000 * np.exp(np.cumsum(rng.normal(0, 0.01, n)))
    spread = rng.uniform(0.003, 0.02, n)
    bars = pd.DataFrame({"available_time": dates.tz_localize("Asia/Kolkata") + pd.Timedelta(hours=15.5),
                         "open": close, "close": close, "high": close * (1 + spread), "low": close * (1 - spread)})
    return bars, pd.Series(rng.uniform(10, 30, n), index=dates)


def test_rows_do_not_change_when_later_sessions_are_removed():
    bars, vix = fake()
    full, short = study.build(bars, vix), study.build(bars.iloc[:500], vix.iloc[:500])
    pd.testing.assert_frame_equal(full.iloc[:len(short)], short)
    assert (full.outcome > full.date).all()


def test_a_year_is_fitted_only_on_earlier_outcomes(monkeypatch):
    bars, vix = fake()
    seen = []

    def spy(train, valid):
        seen.append((train.outcome.max(), valid.outcome.min()))
        return {"ewma": np.zeros((len(valid), 2))}

    monkeypatch.setattr(study, "bands_for_year", spy)
    study.walk(study.build(bars, vix), "2020-01-01", "2021-12-31")
    assert len(seen) == 2 and all(a < b for a, b in seen)


def test_pinball_loss_on_a_known_band():
    assert np.isclose(study.loss(np.array([2.0]), np.array([[1.0, 3.0]]))[0], 0.1)
