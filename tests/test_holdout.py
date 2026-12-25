"""The holdout rules pass and fail as written, and the script will not run twice (T-229)."""
import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("holdout", Path(__file__).resolve().parents[1] / "scripts" / "study" / "run_holdout.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)


def loss(rate_lo, rate_hi, new_pin):
    m = lambda pin: {"confirm": {"interval_90": [rate_lo, rate_hi], "pinball_bp": pin}}
    return {"historical_250": m(20.0), "ewma_student5": m(new_pin)}


def test_each_rule():
    beta = {"shrunk": {"confirm": {"rmse": 0.3}}, "ols_250": {"confirm": {"rmse": 0.4}}}
    cov = {"ewma": {"confirm": {"std_z": 1.0, "qlike": -7.0}}, "sample_250": {"confirm": {"qlike": -6.9}}}
    assert all(h.verdicts(loss(0.04, 0.06, 19.0), loss(0.04, 0.06, 19.0), beta, cov).values())
    bad = h.verdicts(loss(0.06, 0.08, 21.0), loss(0.06, 0.08, 19.0), {**beta, "shrunk": beta["ols_250"]},
                     {**cov, "ewma": {"confirm": {"std_z": 1.3, "qlike": -7.0}}})
    assert not any(bad.values())


def test_a_second_run_is_refused(tmp_path, monkeypatch):
    out = tmp_path / "holdout.json"
    out.write_text("{}")
    monkeypatch.setattr(h, "OUT", out)
    with pytest.raises(SystemExit, match="only run"):
        h.main()
