"""Flags for price limits and thin trading, with the share of days shown (T-303)."""
import pandas as pd

from nifty_analyser.features.quant.limits import limit_flags


def bars(limit_days=0, value=5000.0, n=250):
    return pd.DataFrame({"event_time": pd.bdate_range("2030-01-01", periods=n), "limit_day": [i < limit_days for i in range(n)],
                         "turnover_lacs": value})


def test_quiet_liquid_stock_has_no_flag():
    out = limit_flags(bars(limit_days=4))
    assert out["flags"] == [] and out["limit_day_share"] == 0.016 and out["traded_value_crore"] == 50.0


def test_both_flags_at_their_thresholds():
    assert limit_flags(bars(limit_days=5, value=999.0))["flags"] == ["hits price limits", "thinly traded"]


def test_only_recent_sessions_count():
    out = limit_flags(bars(limit_days=50, n=300))
    assert out["sessions"] == 250 and out["flags"] == [] and out["limit_day_share"] == 0.0
