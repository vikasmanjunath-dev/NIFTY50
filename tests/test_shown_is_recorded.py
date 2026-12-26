"""B-142: a rerun on the same data date showed figures other than the ones on the ledger."""
import pandas as pd

from nifty_analyser.models import day_range
from nifty_analyser.ops import vol_forecast
from nifty_analyser.ops.audit import AuditLog


def frame(prob, low):
    return pd.DataFrame([{"instrument_id": "NSE:A", "event_time": pd.Timestamp("2026-01-09"), "horizon_days": 5, "prob_above_usual": prob, "med_rv": 0.02,
                          "forecast_vol_annualised": prob / 2, "move_low_90": low, "move_high_90": -low}])


def test_a_rerun_shows_the_recorded_forecast_and_keeps_new_names(tmp_path):
    ledger = AuditLog(tmp_path / "vol.jsonl")
    assert vol_forecast.record(ledger, frame(0.4038, -0.05935))
    assert not vol_forecast.record(ledger, frame(0.4072, -0.061))
    fresh = {"prob_above_usual": 0.4072, "forecast_vol_annualised": 0.2, "usual_vol_annualised": 0.1, "move_low_90": -0.061, "move_high_90": 0.061}
    shown = vol_forecast.as_recorded({"NSE:A": dict(fresh), "NSE:NEW": dict(fresh)}, ledger, "2026-01-09", 5)
    assert shown["NSE:A"] == {"prob_above_usual": 0.4038, "forecast_vol_annualised": 0.2019, "usual_vol_annualised": round(0.02 * (252 / 5) ** 0.5, 4),
                              "move_low_90": -0.0593, "move_high_90": 0.0593} and shown["NSE:NEW"] == fresh
    assert vol_forecast.as_recorded({"NSE:A": dict(fresh)}, ledger, "2026-01-09", 20)["NSE:A"] == fresh      # another horizon's record is not borrowed
    assert vol_forecast.as_recorded({"NSE:A": {"prob_above_usual": 0.5}}, ledger, "2026-01-09", 5)["NSE:A"] == {"prob_above_usual": 0.4038}   # no range added


def test_a_rerun_shows_the_recorded_band(tmp_path):
    ledger = AuditLog(tmp_path / "range.jsonl")
    band = lambda low: pd.DataFrame([{"instrument_id": "NSE:A", "event_time": pd.Timestamp("2026-01-09"), "low": low, "high": 0.03, "atr": 0.02}])
    day_range.record_ranges(ledger, band(0.011111))
    day_range.record_ranges(ledger, band(0.019))
    assert day_range.ranges_as_recorded({"NSE:A": {"low": 0.019, "high": 0.03, "atr": 0.02}}, ledger, "2026-01-09")["NSE:A"]["low"] == 0.01111
