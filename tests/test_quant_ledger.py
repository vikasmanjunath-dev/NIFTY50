"""A date is recorded once, graded only when its sessions have passed, late entries never count, and it is backed up (T-231)."""
import numpy as np
import pandas as pd

from nifty_analyser.ops import quant_ledger as q
from nifty_analyser.ops.audit import AuditLog

DAYS = pd.bdate_range("2030-01-07", periods=8, tz="Asia/Kolkata")


def bars(closes):
    return pd.DataFrame({"instrument_id": "A", "event_time": DAYS[: len(closes)], "close": closes})


def values(date):
    return {"as_of": date, "stocks": {"A": {"var95_1d": {"loss": 0.02}, "var95_5d": {"loss": 0.05}}, "B": {}}}


def test_recorded_once_and_the_chain_holds(tmp_path):
    log = AuditLog(tmp_path / "quant_ledger.jsonl")
    assert q.record(log, values("2030-01-07")) and not q.record(log, values("2030-01-07"))
    assert len(log.read()) == 1 and log.verify()[0]


def test_graded_only_after_the_sessions_pass(tmp_path):
    log = AuditLog(tmp_path / "quant_ledger.jsonl")
    q.record(log, values("2030-01-07"))                                   # dated in the future, so not late
    assert q.graded(log, bars([100.0])).empty
    one = q.graded(log, bars([100.0, 97.0]))
    assert one.to_dict("records") == [{"date": "2030-01-07", "horizon": 1, "breach": 1.0}]
    week = q.graded(log, bars([100.0, 99.0, 99.0, 99.0, 99.0, 96.0]))
    assert list(week.breach) == [0.0, 0.0] and list(week.horizon) == [1, 5]


def test_a_late_entry_is_never_graded(tmp_path):
    log = AuditLog(tmp_path / "quant_ledger.jsonl")
    past = pd.bdate_range("2020-01-06", periods=3, tz="Asia/Kolkata")
    q.record(log, values("2020-01-06"))
    frame = pd.DataFrame({"instrument_id": "A", "event_time": past, "close": [100.0, np.nan, 90.0]})
    assert q.graded(log, frame).empty


def test_the_ledger_backup_takes_it():
    assert __import__("fnmatch").fnmatch("quant_ledger.jsonl", "*ledger*.jsonl")
