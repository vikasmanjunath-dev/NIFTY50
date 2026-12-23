import json

import numpy as np
import pandas as pd

from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.vol_forecast import is_late, late_dates, score

DAYS = ["2026-12-22", "2026-12-23", "2026-12-24", "2026-12-28"]


def test_late_means_after_the_next_session_opened():
    assert not is_late("2026-12-23T03:44:59+00:00", "2026-12-22", DAYS)   # 09:14:59 IST
    assert is_late("2026-12-23T03:45:00+00:00", "2026-12-22", DAYS)
    assert not is_late("2026-12-27T12:00:00+00:00", "2026-12-24", DAYS)   # holiday and weekend come from the price store
    assert not is_late("2026-12-28T12:00:00+00:00", "2026-12-28", DAYS)   # store ends here: next weekday stands in
    assert is_late("2026-12-29T12:00:00+00:00", "2026-12-28", DAYS)


def test_late_records_are_scored_apart(tmp_path):
    days = pd.date_range("2026-01-01", periods=12, freq="B", tz="Asia/Kolkata")
    bars = pd.DataFrame({"instrument_id": "NSE:INFY", "event_time": days, "close": 100 * np.exp(np.cumsum(np.full(12, 0.01)))})
    path = tmp_path / "v.jsonl"
    ledger = AuditLog(path)
    for date in ("2026-01-02", "2026-01-05"):
        ledger.append("vol_forecast", {"date": date, "horizon_days": 5, "forecasts": [{"instrument_id": "NSE:INFY", "prob": 0.7, "med_rv": 0.01}]})
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    rows[0]["ts"] = "2026-01-02T13:30:00+00:00"                            # the same evening; the chain is not checked by scoring
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    ledger = AuditLog(path)
    assert late_dates(ledger, bars) == ["2026-01-05"]
    assert score(ledger, bars)["5"]["n"] == 1 and score(ledger, bars, include_late=True)["5"]["n"] == 2
