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


