"""Facts for the Nifty 500 names from the price-return store (T-301)."""
import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("build_quant", ROOT / "scripts" / "build_quant.py")
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
DAYS = pd.bdate_range("2028-01-03", periods=600, tz="Asia/Kolkata")


def rows(symbol, days=DAYS, segment="small", suspect_at=None):
    close = 100 * np.exp(np.cumsum(np.random.default_rng(1).normal(0, 0.01, len(days))))
    frame = pd.DataFrame({"symbol": symbol, "segment": segment, "sector": "X", "event_time": days, "close": close, "volume": 1000.0, "suspect": False})
    if suspect_at is not None:
        frame.loc[suspect_at, "suspect"] = True
        frame.loc[:suspect_at, "close"] *= 10          # an unpriced action: earlier prices are on another basis
    return frame


def test_members_priced_on_the_last_day_are_labelled():
    out = build.facts500(pd.concat([rows("AAA"), rows("OLD", DAYS[:-1]), rows("OUT", segment=None)]))
    assert list(out["stocks"]) == ["AAA"] and "dividends not added back" in out["basis"]
    assert out["stocks"]["AAA"]["segment"] == "small" and out["stocks"]["AAA"]["facts"]["vol_20d"]["value"] > 0
    assert "var95_5d" not in out["stocks"]["AAA"]        # no loss figure before the method is tested on these names


def test_no_figure_spans_a_quarantined_day():
    stock = build.facts500(rows("BAD", suspect_at=300))["stocks"]["BAD"]
    assert stock["history_from"] == str(DAYS[301].date())
    assert stock["facts"]["max_drawdown"]["value"] > -0.5 and stock["facts"]["vol_20d"]["n"] == 299


def test_refresh_runs_it_after_the_500_bars():
    source = (ROOT / "scripts" / "daily_refresh.py").read_text()
    assert source.index('"build_bars500.py"') < source.index('("build_quant.py", ["--500"], 120)')


def test_only_cells_the_study_passed_get_a_loss_figure():
    study = build._script("run_var_study")
    bars = pd.concat([rows("AAA"), rows("BBB", segment="mid")])
    cell = {"method": "ewma_student5", "show": True, "holdout": {"breach_rate": 0.06}}
    report = {"segments": {"small": {"1": cell, "5": cell | {"show": False}}, "mid": {"1": cell | {"show": False}}}}
    out = build.loss500(bars, report, study)
    assert list(out) == ["AAA"] and list(out["AAA"]) == ["var95_1d"] and 0 < out["AAA"]["var95_1d"]["loss"] < 0.1
