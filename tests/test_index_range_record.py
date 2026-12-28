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
