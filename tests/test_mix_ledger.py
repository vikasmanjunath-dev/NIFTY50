"""Recorded once per date, only with forecasts of that date, graded after five sessions, chain intact (T-279)."""
import numpy as np
import pandas as pd

from nifty_analyser.ops import mix_ledger as m
from nifty_analyser.ops.audit import AuditLog

NAMES = [f"N{i:02d}" for i in range(35)]
VALUES = {"as_of": "2030-01-07", "stocks": {},
          "mix": {"names": NAMES, "correlation": np.eye(35).tolist(), "level_multiplier": 1.0, "horizon_days": 5, "loss_k": 1.561}}
VOLS = {"data_date": "2030-01-07", "forecasts": {n: {"forecast_vol_annualised": 0.2} for n in NAMES}}
DAYS = pd.bdate_range("2030-01-07", periods=6, tz="Asia/Kolkata")


def bars(last):
    closes = [100.0] * 5 + [last]
    return pd.DataFrame([{"instrument_id": n, "event_time": d, "close": c} for n in NAMES for d, c in zip(DAYS, closes)])


def test_once_per_date_and_only_with_matching_forecasts(tmp_path):
    log = AuditLog(tmp_path / "mix_ledger.jsonl")
    assert not m.record(log, VALUES, VOLS | {"data_date": "2030-01-06"}) and log.read() == []
    assert m.record(log, VALUES, VOLS) and not m.record(log, VALUES, VOLS) and log.verify()[0]
    assert len(log.read()[0]["payload"]["mixes"]) == m.MIXES
    assert m.reference_mixes(NAMES) == m.reference_mixes(NAMES[::-1])


def test_graded_after_the_sessions_pass(tmp_path):
    log = AuditLog(tmp_path / "mix_ledger.jsonl")
    m.record(log, VALUES, VOLS)
    assert m.graded(log, bars(100.0)[lambda b: b.event_time < DAYS[5]]).empty
    fall = m.graded(log, bars(80.0)).iloc[0]
    assert fall.breach == 1.0 and fall.z2 > 4
    calm = m.graded(log, bars(100.0)).iloc[0]
    assert calm.breach == 0.0 and calm.z2 == 0.0
