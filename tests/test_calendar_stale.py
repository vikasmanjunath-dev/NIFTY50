"""F-401: the stale warning counts missed sessions, not calendar days."""
from datetime import date, datetime

from nifty_analyser.features.calendar import is_stale, sessions_behind


def test_holiday_weekend_is_not_stale_but_two_missed_sessions_are():
    holidays = {"2026-12-25"}
    assert sessions_behind(date(2026, 12, 24), datetime(2026, 12, 28, 10), holidays) == 0
    assert not is_stale(sessions_behind(date(2026, 12, 24), datetime(2026, 12, 28, 10), set()))   # holiday not entered
    assert is_stale(sessions_behind(date(2026, 12, 24), datetime(2026, 12, 30, 10), holidays))    # 28 and 29 missed
