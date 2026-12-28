"""F-308: log tomorrow's Nifty 50 index range bands (linear model and EWMA) before the open. Rule: docs/INDEX_RANGE_FORWARD_RULE.md.
Appends to its own hash-chained ledger, one row per data date; nothing is shown in the app. scripts/daily_refresh.py runs it;
by hand: python3 scripts/record_index_range.py"""
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
