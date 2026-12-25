"""The loss figure uses returns up to today and no further, a stale index hides beta, a failed build keeps the old file (T-230)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


b, var, beta = load("build_quant"), load("run_var_study"), load("run_beta_study")


def returns(n=600, seed=0):
    days = pd.bdate_range("2023-01-02", periods=n)
    return pd.DataFrame(np.random.default_rng(seed).normal(0, 0.01, (n, 3)), index=days, columns=["a", "b", "c"])


def test_next_session_loss_includes_the_last_day():
    r = returns()
    out = b.loss_next(var.quantiles, r)
    expected = -np.expm1(r.tail(250).a.quantile(0.05))
    assert out["var95_1d"]["a"]["loss"] > 0 and set(out) == {"var95_1d", "var95_5d"}
    five = r.a.rolling(5).sum().tail(250).quantile(0.05)
    assert np.isclose(out["var95_5d"]["a"]["loss"], -np.expm1(five)) and abs(out["var95_1d"]["a"]["loss"] - expected) < 0.01
    crash = r.copy()
    crash.iloc[-1] = -0.2
    assert b.loss_next(var.quantiles, crash)["var95_1d"]["a"]["loss"] > 2 * out["var95_1d"]["a"]["loss"]


def test_a_stale_index_gives_no_beta():
    r = returns()
    market = r.mean(axis=1)
    assert set(b.shrunk_betas(beta.estimates, r, market)) == {"a", "b", "c"}
    market.iloc[-20:] = np.nan
    assert b.shrunk_betas(beta.estimates, r, market) == {}


def test_a_failed_build_leaves_the_old_file(tmp_path, monkeypatch):
    out = tmp_path / "quant.json"
    out.write_text("old")
    monkeypatch.setattr(b, "OUT", out)
    monkeypatch.setattr(b, "load_universe_bars", lambda: (_ for _ in ()).throw(RuntimeError("no store")))
    with pytest.raises(RuntimeError):
        b.main()
    assert out.read_text() == "old"


def test_the_daily_run_builds_after_the_forecast_and_never_depends_on_it():
    source = (ROOT / "scripts" / "daily_refresh.py").read_text()
    assert source.index('run("forecast_volatility.py"') < source.index('"build_quant.py"')


def test_incomplete_days_are_not_recorded_and_stale_names_get_no_figure():
    stocks = {n: {"facts": {"return_1m": {"as_of": d}}} for n, d in (("A", "2030-01-02"), ("B", "2030-01-02"), ("C", "2030-01-01"))}
    assert b.current_only({"A": 1, "C": 2, "Z": 3}, stocks, "2030-01-02") == {"A": 1}
    assert not b.complete(stocks, {"A", "B", "C"}, "2030-01-02") and b.complete(stocks, {"A", "B"}, "2030-01-02")
