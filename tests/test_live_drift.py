"""A planted shift raises an alert, steady records do not, and only recent dates count (T-323)."""
import pandas as pd

from nifty_analyser.monitoring.live_drift import health_line, levels, recent
from tests.test_promises import graded


def test_steady_records_are_ok_and_thin_ones_wait():
    assert [c["level"] for c in levels(graded(60, 0.90, 0.0))] == ["ok", "ok"]
    name, ok, note = health_line(levels(graded(10, 0.90, 0.0)))
    assert ok and "not judgeable" in note


def test_a_planted_shift_raises_an_alert():
    old, new = graded(100, 0.90, 0.0), graded(60, 0.65, 0.2)
    new["date"] = "e" + new.date
    both = pd.concat([old, new])
    assert recent(both).date.str.startswith("e").all()
    found = levels(both)
    assert [c["level"] for c in found] == ["alert", "alert"] and health_line(found)[1] is False
