"""The daily refresh of delivery and institutional flows adds data and never erases it."""
import importlib.util
from pathlib import Path

import pandas as pd


def _script(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parents[1] / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _flows(days, values):
    return pd.DataFrame({"event_time": pd.to_datetime(days), "net_investment_cr": values,
                         "quality_flag": ["FAIL" if v is None else "PASS" for v in values]})


def test_merge_keeps_history_and_never_replaces_a_figure_with_a_gap(tmp_path):
    path = tmp_path / "f.parquet"
    _flows(["2026-01-01", "2026-01-02"], [1.0, 2.0]).to_parquet(path)
    out = _script("backfill_fii_dii").merge(path, _flows(["2026-01-02", "2026-01-05"], [None, 3.0]))
    assert list(out.net_investment_cr) == [1.0, 2.0, 3.0]


def test_recent_delivery_run_skips_old_holidays():
    pending = _script("backfill_delivery").pending_days({"2026-03-02", "2026-03-20"}, pd.Timestamp("2026-03-24"), True)
    assert str(pending[0].date()) == "2026-03-06" and pd.Timestamp("2026-03-23") in pending


def test_an_implausible_revenue_jump_is_reported():
    def rows(*items):
        return pd.DataFrame([{"instrument_id": "NSE:X", "event_time": pd.Timestamp(q, tz="Asia/Kolkata"),
                              "quality_flag": "PASS", "revenue": r} for q, r in items])

    implausible = _script("refresh_fundamentals").implausible
    assert len(implausible(rows(("2026-06-30", 100.0)), rows(("2026-09-30", 205.0)))) == 1
    assert implausible(rows(("2026-06-30", 100.0)), rows(("2026-09-30", 130.0))) == []


def test_only_companies_missing_a_quarter_are_asked_and_a_failure_is_retried(monkeypatch, capsys):
    mod = _script("refresh_fundamentals")
    ends = pd.date_range("2024-12-31", "2026-09-30", freq=pd.offsets.QuarterEnd(startingMonth=3))
    assert mod.up_to_date(set(ends), pd.Timestamp("2026-12-15"))
    assert not mod.up_to_date(set(ends[:-1]), pd.Timestamp("2026-12-15"))
    assert not mod.up_to_date(set(ends), pd.Timestamp("2027-01-05"))        # December's quarter has ended
    calls = []

    def flaky(iid, have):
        calls.append(iid)
        if len(calls) == 1:
            raise RuntimeError("slow exchange")
        return pd.DataFrame(columns=["quality_flag"])

    monkeypatch.setattr(mod, "ingest_new_quarters", flaky)
    monkeypatch.setattr(mod, "RETRY_AFTER_SECONDS", 0)
    monkeypatch.setattr(mod, "PATHS", [Path("/nonexistent/a"), Path("/nonexistent/b")])
    assert mod.run(["NSE:TCS"]) == 0 and calls == ["NSE:TCS", "NSE:TCS"]
