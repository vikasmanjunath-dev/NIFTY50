"""B-317: a truncated or half-day download must not replace the stored index history."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import backfill_global as job


def frame(first, n):
    days = pd.bdate_range(first, periods=n)
    return pd.DataFrame({c: 100.0 for c in ("open", "high", "low", "close")}, index=days)


def test_short_history_is_refused_and_the_rest_still_refresh(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "OUT", tmp_path)
    monkeypatch.setattr(job, "fetch", lambda ticker: frame("2024-01-01", 100))
    assert job.main() == 0
    monkeypatch.setattr(job, "fetch", lambda ticker: frame("2024-01-01", 10) if ticker == "^GSPC" else frame("2024-01-01", 101))
    assert job.main() == 1
    assert len(pd.read_parquet(tmp_path / "spx.parquet")) == 100
    assert len(pd.read_parquet(tmp_path / "nifty.parquet")) == 101


def test_a_session_that_has_not_closed_is_not_stored(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "OUT", tmp_path)
    tomorrow = pd.Timestamp.now().normalize() + pd.Timedelta(days=1)
    days = pd.DatetimeIndex([pd.Timestamp("2024-01-01"), tomorrow])
    monkeypatch.setattr(job, "fetch", lambda ticker: pd.DataFrame({c: 100.0 for c in ("open", "high", "low", "close")}, index=days))
    job.main()
    assert len(pd.read_parquet(tmp_path / "nifty.parquet")) == 1
