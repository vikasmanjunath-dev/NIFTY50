"""F-308: log tomorrow's Nifty 50 index range bands (linear model and EWMA) before the open. Rule: docs/INDEX_RANGE_FORWARD_RULE.md.
Appends to its own hash-chained ledger, one row per data date; nothing is shown in the app. scripts/daily_refresh.py runs it;
by hand: python3 scripts/record_index_range.py"""
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "study")]
import run_index_range as study  # noqa: E402

from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR  # noqa: E402
from nifty_analyser.ops.audit import AuditLog  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
KIND = "index_range"


def next_weekday(day):
    day += timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


