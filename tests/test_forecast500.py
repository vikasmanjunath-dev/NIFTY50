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
