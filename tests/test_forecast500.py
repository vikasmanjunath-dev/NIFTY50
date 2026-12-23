import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_500_track_never_writes_to_the_nifty_50_ledger():
    forecast = load("forecast_500")
    source = (ROOT / "scripts" / "forecast_volatility.py").read_text()
    assert forecast.LEDGER.name == "vol_ledger500.jsonl" and "vol_ledger.jsonl" in source and "vol_ledger500" not in source
    assert "vol_ledger.jsonl" not in (ROOT / "scripts" / "forecast_500.py").read_text().replace("vol_ledger500.jsonl", "")


def test_segments_the_unseen_test_removed_get_no_forecast(monkeypatch, tmp_path):
    forecast = load("forecast_500")
    report = {"segments": {"large": {"decision": "forecast: KR7.1 met"}, "mid": {"decision": "forecast, labelled weaker"},
                           "small": {"decision": "no forecast (K-5)"}, "other": {"decision": "forecast"}}}
    (tmp_path / "reports").mkdir()
    (tmp_path / "reports" / "vol_unseen.json").write_text(__import__("json").dumps(report))
    monkeypatch.setattr(forecast, "PROJECT_ROOT", tmp_path)
    assert forecast.allowed_segments() == {"large", "mid"}


def test_the_daily_refresh_runs_the_500_steps_after_the_nifty_50_forecast():
    text = (ROOT / "scripts" / "daily_refresh.py").read_text()
    assert text.index('run("forecast_volatility.py")') < text.index("forecast_500.py") and "timeout=limit" in text


def test_the_daily_refresh_collects_all_three_minute_intervals_last():
    text = (ROOT / "scripts" / "daily_refresh.py").read_text()
    assert text.index("forecast_500.py") < text.index("fetch_intraday_yahoo.py")
    assert all(f'"--interval", "{iv}"' in text for iv in ("1m", "5m", "15m"))


def test_a_500_ledger_entry_is_graded_from_bars_in_the_500_schema(tmp_path):
    import numpy as np
    import pandas as pd

    from nifty_analyser.ops.audit import AuditLog
    from nifty_analyser.ops.vol_forecast import score
    days = pd.bdate_range("2026-10-01", periods=40, tz="Asia/Kolkata")
    rows, forecasts = [], []
    for k, sym in enumerate(("AAA", "BBB", "CCC", "DDD")):
        close = 100 * np.cumprod(1 + np.where(np.arange(40) % 2, 0.03 * (k + 1), -0.03 * (k + 1)) * 0.5)
        rows += [dict(instrument_id=f"NSE:{sym}", event_time=d, available_time=d + pd.Timedelta(hours=21), open=c, high=c * 1.01, low=c * 0.99, close=c, volume=1.0)
                 for d, c in zip(days, close)]
        forecasts.append({"instrument_id": f"NSE:{sym}", "prob": 0.4 + 0.15 * k, "med_rv": 0.03, "forecast_vol": 0.3, "low_90": -0.1, "high_90": 0.1})
    ledger = AuditLog(tmp_path / "vol_ledger500.jsonl")
    ledger.append("vol_forecast", {"date": str(days[10].date()), "horizon_days": 5, "model": "v500-1", "forecasts": forecasts})
    result = score(ledger, pd.DataFrame(rows), include_late=True)  # written today for an old date, so late (D-015)
    assert result["5"]["n"] == 4 and "coverage_90" in result["5"]


def test_the_adaptive_width_grows_after_misses_and_shrinks_after_hits_using_only_known_outcomes():
    import numpy as np
    import pandas as pd
    run = load("run_vol_500")
    days = pd.bdate_range("2026-01-01", periods=80)
    def frame(r):
        return pd.DataFrame({"event_time": days, "outcome_time": days + pd.Timedelta(days=7), "logrv": np.log(0.05), "ret5": r})
    _, miss_mult = run.adaptive_path(frame(0.20), -1.6, 1.6)      # every move is outside the +-8% range
    _, hit_mult = run.adaptive_path(frame(0.0), -1.6, 1.6)
    assert miss_mult > 1.0 > hit_mult
    mults, _ = run.adaptive_path(frame(0.20), -1.6, 1.6)
    assert (mults[:6] == 1.0).all()     # nothing is known for the first week, so nothing has moved


def test_corporate_actions_are_refreshed_before_prices_are_adjusted():
    text = (Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py").read_text()
    assert text.index("fetch_corporate_actions.py") < text.index("build_bars500.py")   # B-81: a missing split shows as a false 50% crash
