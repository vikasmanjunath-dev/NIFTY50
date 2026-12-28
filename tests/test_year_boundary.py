"""F-321: the dated jobs on 2027-01-01 and 2027-01-04, with fixed clocks and temporary data."""
import sys
from datetime import date, datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import daily_refresh
import forward_report

from nifty_analyser.features.calendar import events, next_gap
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.preopen import build, gap_history

ist = lambda s: pd.Timestamp(s, tz="Asia/Kolkata")
NEW_YEAR = frozenset({date(2027, 1, 1)})


def test_the_refresh_is_due_for_the_last_2026_session_until_the_next_open():
    due = daily_refresh.forecast_due
    assert due(datetime(2027, 1, 1, 10), "2026-12-30", NEW_YEAR)            # holiday: Thursday 31 Dec still missing
    assert not due(datetime(2027, 1, 1, 10), "2026-12-31", NEW_YEAR)
    assert due(datetime(2027, 1, 4, 9), "2026-12-30", NEW_YEAR) and not due(datetime(2027, 1, 4, 9, 15), "2026-12-30", NEW_YEAR)
    assert due(datetime(2027, 1, 4, 17), "2026-12-31", NEW_YEAR)


def test_the_pre_open_list_builds_across_the_year_end():
    days = pd.bdate_range("2026-09-01", "2027-01-04", tz="Asia/Kolkata")
    spx = pd.DataFrame({"available_time": days + pd.Timedelta("1 day 02:30:00"), "close": [100.0 + i % 2 for i in range(len(days))]})
    bars = pd.DataFrame({"instrument_id": "NSE:INFY", "event_time": days, "open": 100.0, "close": 100.0})
    meetings = pd.DataFrame({"instrument_id": ["NSE:INFY"], "meeting_date": [ist("2027-01-04")], "is_results": True, "available_time": [ist("2026-12-20")]})
    out = build(gap_history(bars, spx), spx, meetings, {}, ["NSE:INFY"], ist("2027-01-04 08:30"), min_days=10)
    assert out["session"] == "2027-01-04" and out["rows"][0]["results_today"]


def test_calendar_and_gap_cross_the_year():
    meetings = pd.DataFrame({"instrument_id": ["NSE:INFY"], "meeting_date": [ist("2027-01-12")], "is_results": True, "available_time": [ist("2026-12-20")]})
    changes = pd.DataFrame(columns=["instrument_id", "event_time", "available_time", "action", "reason"])
    got = events(ist("2026-12-28"), meetings, [], ist("2026-12-27"), changes)
    assert list(got.date.dt.year) == [2027]
    assert next_gap("2026-12-31", {"2027-01-01"}) == {"first": "2027-01-01", "last": "2027-01-03", "reopens": "2027-01-04"}


def test_the_forward_report_lists_dates_from_both_years(tmp_path):
    log = AuditLog(tmp_path / "l.jsonl")
    for day in ("2026-12-31", "2027-01-04"):
        log.append("vol_forecast", {"date": day, "horizon_days": 5, "forecasts": {}})
    text = forward_report.render(log, {})
    assert "| 2026-12-31 |" in text and "| 2027-01-04 |" in text and "2 data date(s)" in text
