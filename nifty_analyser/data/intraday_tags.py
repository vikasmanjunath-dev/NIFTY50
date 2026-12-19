"""Segment and liquidity tags for intraday names (T-169, KR8.1). One table the intraday panels join on, built from the same
index lists and price store as the daily Nifty 500 page, so counts agree with it by construction."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from nifty_analyser.data.universe500 import members

GROUPS = ("nifty50", "nifty100_ex50", "midcap150", "smallcap250")


def tags(index_lists: Path, bars: pd.DataFrame, nifty50: set[str], window: int = 126) -> pd.DataFrame:
    """symbol, segment (large, mid, small), group (nifty50, nifty100_ex50, midcap150, smallcap250), sector, liquidity (high, mid, low).
    Liquidity is the tercile of the median traded value over the last `window` sessions, ranked across all names; names with no history get NaN."""
    m = members(index_lists)[["symbol", "segment", "sector"]].copy()
    m["group"] = [("nifty50" if s in nifty50 else "nifty100_ex50") if seg == "large" else ("midcap150" if seg == "mid" else "smallcap250")
                  for s, seg in zip(m.symbol, m.segment)]
    days = sorted(bars.event_time.unique())[-window:]
    typical = bars[bars.event_time.isin(days)].groupby("symbol").turnover_lacs.median()
    m["median_value_lacs"] = m.symbol.map(typical)
    m["liquidity"] = pd.qcut(m.median_value_lacs.rank(method="first"), 3, labels=["low", "mid", "high"]).astype(object)
    return m.reset_index(drop=True)


def counts(table: pd.DataFrame, present: set[str] | None = None) -> dict:
    """Names per segment and group; with `present` (symbols that have intraday bars) also how many are missing from the feed."""
    out = {"segments": table.segment.value_counts().to_dict(), "groups": table.group.value_counts().to_dict()}
    if present is not None:
        out["with_bars"] = int(table.symbol.isin(present).sum())
        out["without_bars"] = sorted(table.symbol[~table.symbol.isin(present)])
    return out
