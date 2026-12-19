"""Intraday breadth by segment for one 5-minute snapshot (T-189, KR8.3). Descriptive context, not a signal (R-18).

Input: one row per stock with symbol, segment (large|mid|small), close, prev_close, vwap, day_high, day_low, high, low (latest completed bar and the
session so far). Output per segment plus 'all': names, advancers, decliners, unchanged, share above VWAP, new day highs, new day lows, dispersion
(standard deviation of returns, in percent) and the median return. Names missing a price or previous close are counted in `missing`, never as flat."""
from __future__ import annotations

import numpy as np
import pandas as pd

NEED = ["symbol", "segment", "close", "prev_close", "vwap", "day_high", "day_low", "high", "low"]


def one(g: pd.DataFrame) -> dict:
    ok = g.close.notna() & (g.prev_close > 0)
    r = (g.close / g.prev_close - 1)[ok]
    v = g[g.close.notna() & g.vwap.notna()]
    n = int(ok.sum())
    return {"names": int(len(g)), "missing": int(len(g) - n), "advancers": int((r > 0).sum()), "decliners": int((r < 0).sum()), "unchanged": int((r == 0).sum()),
            "above_vwap_share": round(float((v.close > v.vwap).mean()), 4) if len(v) else None,
            "new_day_highs": int((g.high >= g.day_high).sum()), "new_day_lows": int((g.low <= g.day_low).sum()),
            "dispersion_pct": round(float(r.std(ddof=1) * 100), 3) if n > 1 else None, "median_return_pct": round(float(r.median() * 100), 3) if n else None}


def breadth(snapshot: pd.DataFrame) -> dict:
    """{'all': {...}, 'large': {...}, 'mid': {...}, 'small': {...}} (a segment with no names is omitted)."""
    miss = set(NEED) - set(snapshot.columns)
    if miss:
        raise ValueError(f"missing columns: {sorted(miss)}")
    out = {"all": one(snapshot)}
    for seg, g in snapshot.groupby("segment", sort=True):
        out[str(seg)] = one(g)
    return out
