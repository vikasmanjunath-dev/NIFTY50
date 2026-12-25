"""Catch-up at login runs only while a missed forecast can still be recorded in time (T-245)."""
from datetime import datetime

from tests.refresh_script import load

due = load().forecast_due


def test_before_and_after_the_next_open():
    assert due(datetime(2026, 12, 28, 9, 14), "2026-12-23")       # Monday, Friday 25th not recorded, not yet open
    assert not due(datetime(2026, 12, 28, 9, 15), "2026-12-23")   # open: too late to count
    assert due(datetime(2026, 12, 22, 20, 0), "2026-12-21")       # same evening


def test_nothing_due_when_recorded_and_before_the_close():
    assert not due(datetime(2026, 12, 22, 20, 0), "2026-12-22")
    assert not due(datetime(2026, 12, 22, 12, 0), "2026-12-21")   # Tuesday noon: Monday's chance ended at 09:15
