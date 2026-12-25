"""Why a loss figure may understate what can happen (T-303, R-14): a price that hits its daily limit could not move
as far as it would have, and a thinly traded stock may not be sold at its close. The figure is kept and flagged."""
from __future__ import annotations

import pandas as pd

WINDOW = 250
LIMIT_SHARE = 0.02          # closed pinned at a limit on 2 days in 100 or more
THIN_LACS = 1000.0          # median daily traded value below 10 crore rupees


def limit_flags(bars: pd.DataFrame) -> dict:
    """`bars`: one stock's rows with event_time, limit_day and turnover_lacs; the last WINDOW sessions are read."""
    last = bars.sort_values("event_time").tail(WINDOW)
    share = float(last.limit_day.fillna(False).astype(bool).mean()) if len(last) else 0.0
    value = last.turnover_lacs.median()
    flags = []
    if share >= LIMIT_SHARE:
        flags.append("hits price limits")
    if pd.notna(value) and value < THIN_LACS:
        flags.append("thinly traded")
    return {"limit_day_share": round(share, 4), "sessions": int(len(last)),
            "traded_value_crore": None if pd.isna(value) else round(float(value) / 100, 2), "flags": flags}
