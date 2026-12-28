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
