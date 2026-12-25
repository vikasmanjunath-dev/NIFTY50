"""Oddities in recent price bars, counted for the System page (T-251). A count to look at, not a correction."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.data.index_membership import instrument_ids_as_of

BIG_MOVE = 0.15
SESSIONS = 30


def find(bars: pd.DataFrame, sessions: int = SESSIONS, members=instrument_ids_as_of) -> list[dict]:
    """kind, stock, date for the newest `sessions` dates. A date with bars for under half the members is not a session."""
    if bars.empty:
        return []
    f = bars.assign(day=bars.event_time.dt.strftime("%Y-%m-%d"))
    counts = f[f.close.notna()].groupby("day").instrument_id.nunique()
    days = [d for d in sorted(counts.index) if counts[d] >= len(members(d)) / 2][-(sessions + 1):]
    f = f[f.day.isin(days)]
    out = [{"kind": "duplicate bar", "stock": i, "date": d} for i, d in f[f.duplicated(["instrument_id", "day"])][["instrument_id", "day"]].itertuples(index=False)]
    f = f.drop_duplicates(["instrument_id", "day"])
    close = f.pivot(index="day", columns="instrument_id", values="close")
    move = close / close.shift(1) - 1
    for day in days[1:]:
        for stock in sorted(members(day)):
            if stock not in close or pd.isna(close.at[day, stock]):
                out.append({"kind": "no price", "stock": stock, "date": day})
            elif abs(move.at[day, stock]) > BIG_MOVE:
                out.append({"kind": "large move", "stock": stock, "date": day})
    quiet = f[(f.volume == 0) & f.close.notna() & f.day.isin(days[1:])]
    out += [{"kind": "no volume", "stock": i, "date": d} for i, d in quiet[["instrument_id", "day"]].itertuples(index=False)]
    return sorted(out, key=lambda a: (a["date"], a["kind"], a["stock"]), reverse=True)
