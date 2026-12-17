"""Descriptive measures of one day's move for every covered stock (KR7.4, T-144 to T-146). Pure description: nothing here predicts.

Inputs are the adjusted bars from ``scripts/build_bars500.py``. Every baseline uses days BEFORE the day described."""
from __future__ import annotations

import numpy as np
import pandas as pd

MEASURES = ["ret", "market_part", "sector_part", "own_part", "gap", "intraday", "surprise", "rel_volume", "rel_trades", "close_vs_vwap",
            "delivery_pct", "delivery_vs_usual", "dist_52w_high", "dist_52w_low"]


def measures(bars: pd.DataFrame, universe: pd.Series | None = None) -> pd.DataFrame:
    """One row per stock-day. ``universe`` flags the rows that define the market and sector averages (default: in_universe)."""
    b = bars.sort_values(["symbol", "event_time"]).reset_index(drop=True)
    g = b.groupby("symbol", sort=False)
    prior = lambda col, w, how: g[col].transform(lambda s: getattr(s.shift(1).rolling(w, min_periods=w // 2), how)())
    b["ret"] = b.close / g.close.shift(1) - 1
    b["gap"] = b.open / g.close.shift(1) - 1
    b["intraday"] = b.close / b.open - 1
    sd = b.assign(r=b.ret).groupby("symbol", sort=False).r.transform(lambda s: s.shift(1).rolling(60, min_periods=30).std())
    b["surprise"] = b.ret / sd.where(sd > 0)
    b["rel_volume"] = b.volume / prior("volume", 20, "median").where(lambda s: s > 0)
    b["rel_trades"] = b.trades / prior("trades", 20, "median").where(lambda s: s > 0)
    b["close_vs_vwap"] = b.close / b.vwap.where(b.vwap > 0) - 1
    b["delivery_vs_usual"] = b.delivery_pct - prior("delivery_pct", 20, "mean")
    b["dist_52w_high"] = b.close / g.high.transform(lambda s: s.rolling(252, min_periods=120).max()) - 1
    b["dist_52w_low"] = b.close / g.low.transform(lambda s: s.rolling(252, min_periods=120).min()) - 1
    core = (b.in_universe if universe is None else universe).fillna(False).astype(bool) & b.ret.notna()
    day = b.event_time
    b["market_part"] = b.ret.where(core).groupby(day).transform("mean")
    sector_mean = b.ret.where(core).groupby([day, b.sector]).transform("mean")
    b["sector_part"] = (sector_mean - b.market_part).where(b.sector.notna(), 0.0)
    b["own_part"] = b.ret - b.market_part - b.sector_part   # the three parts add to the return
    return b


def breadth(m: pd.DataFrame) -> pd.DataFrame:
    """Per day and segment: how many stocks rose, fell, sit at a 52-week high or low, and how far apart the moves are."""
    core = m[m.in_universe.fillna(False).astype(bool) & m.ret.notna() & m.segment.notna()]
    c = core.assign(_up=core.ret > 0, _down=core.ret < 0, _flat=core.ret == 0, _hi=core.dist_52w_high >= -0.001, _lo=core.dist_52w_low <= 0.001,
                    _bu=core.ret >= 0.05, _bd=core.ret <= -0.05)
    out = c.groupby(["event_time", "segment"]).agg(stocks=("ret", "size"), up=("_up", "sum"), down=("_down", "sum"), flat=("_flat", "sum"),
                                                   median_ret=("ret", "median"), mean_ret=("ret", "mean"), dispersion=("own_part", "std"),
                                                   at_52w_high=("_hi", "sum"), at_52w_low=("_lo", "sum"), big_up=("_bu", "sum"), big_down=("_bd", "sum"))
    return out.reset_index()
