import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import record_index_range as r
from nifty_analyser.ops.audit import AuditLog


def _data(n=400):
    rng = np.random.default_rng(0)
    days = pd.bdate_range("2025-01-01", periods=n)
    close = 100 * np.exp(rng.normal(0, 0.01, n).cumsum())
    half = rng.uniform(0.002, 0.01, n)
    bars = pd.DataFrame({"available_time": days.tz_localize("Asia/Kolkata") + pd.Timedelta(hours=16), "open": close * (1 + rng.normal(0, 0.002, n)),
                         "high": close * (1 + half), "low": close * (1 - half), "close": close})
    return bars, pd.Series(rng.uniform(10, 20, n), index=days)


def test_one_row_per_data_date_and_late_rows_are_flagged(tmp_path):
    bars, vix = _data()
    log = AuditLog(tmp_path / "l.jsonl")
    day = bars.available_time.iloc[-1].date()
    early = datetime(day.year, day.month, day.day, 20, tzinfo=r.IST)
    first = r.record(bars, vix, log, early)["payload"]
    assert first["late"] is False and first["linear"][0] < first["linear"][1] and first["data_date"] == str(day)
    assert r.record(bars, vix, log, early) is None and len(log.read()) == 1 and log.verify()[0]
    later = r.next_weekday(day)
    log2 = AuditLog(tmp_path / "m.jsonl")
    assert r.record(bars, vix, log2, datetime(later.year, later.month, later.day, 9, 15, tzinfo=r.IST))["payload"]["late"] is True


def test_a_bar_from_before_the_close_is_not_logged(tmp_path):
    import pytest
    bars, vix = _data()
    log = AuditLog(tmp_path / "l.jsonl")
    day = bars.available_time.iloc[-1].date()
    at = lambda h: datetime(day.year, day.month, day.day, h, tzinfo=r.IST)
    for now, fetched in ((at(11), None), (at(20), at(11))):
        with pytest.raises(ValueError):
            r.record(bars, vix, log, now, fetched)
    assert log.read() == []


def test_the_daily_refresh_runs_it_and_a_refusal_never_fails_the_refresh(monkeypatch, capsys):
    import subprocess

    from tests.refresh_script import load

    daily = load()
    asked = []

    def refuse(cmd, **kw):
        asked.append(Path(cmd[1]).name)
        raise subprocess.CalledProcessError(1, cmd)

    monkeypatch.setattr(daily.subprocess, "run", refuse)
    daily.side_record("record_index_range.py", timeout=300)
    assert asked == ["record_index_range.py"] and daily.failed == [] and daily.failed_calls == {}
    assert "did not log" in capsys.readouterr().out
    monkeypatch.setattr(daily, "started_at", 0.0)
    daily.side_record("record_index_range.py", timeout=300)
    assert len(asked) == 1 and daily.failed == []                          # past the deadline: not started, not a failure
    source = (Path(__file__).resolve().parents[1] / "scripts" / "daily_refresh.py").read_text()
    assert source.index('"backfill_global.py"') < source.index('side_record("record_index_range.py"')
