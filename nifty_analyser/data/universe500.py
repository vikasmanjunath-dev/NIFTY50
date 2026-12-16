"""Who is covered (D-007): official index lists saved with their date for tags and sectors, and a point-in-time liquidity
universe for research, so that stocks which later fell out or delisted stay in their past."""
from __future__ import annotations

from pathlib import Path

import re

import pandas as pd

LISTS = ("nifty100", "niftymidcap150", "niftysmallcap250")
SEGMENT = {"nifty100": "large", "niftymidcap150": "mid", "niftysmallcap250": "small"}
URL = "https://nsearchives.nseindia.com/content/indices/ind_{name}list.csv"


def members(folder: Path, as_of: str | None = None) -> pd.DataFrame:
    """symbol, segment, sector, isin from the newest saved list on or before ``as_of`` (the oldest one if none is that early)."""
    days = sorted(p.name for p in folder.iterdir() if p.is_dir()) if folder.exists() else []
    if not days:
        return pd.DataFrame(columns=["symbol", "segment", "sector", "isin", "list_date"])
    earlier = [d for d in days if as_of is None or d <= as_of]
    day = earlier[-1] if earlier else days[0]
    frames = []
    for name in LISTS:
        df = pd.read_csv(folder / day / f"{name}.csv")
        frames.append(pd.DataFrame({"symbol": df["Symbol"].str.strip(), "segment": SEGMENT[name], "sector": df["Industry"].str.strip(),
                                    "isin": df["ISIN Code"].str.strip(), "list_date": day}))
    return pd.concat(frames, ignore_index=True).drop_duplicates("symbol")


_DEAD_FUND = re.compile(r"BEES|ETF|GOLD|SILVER|NIFTY|SENSEX|SETF|LOVOL|LIQUID|GILT")


def is_fund(symbol: str, etf_symbols: set[str], isin: dict[str, str]) -> bool:
    """ETFs and funds trade as equity but are not companies. NSE's ETF list and ISIN codes (INF…) decide for current names;
    a name no longer listed (so absent from both lists) is judged by its name."""
    if symbol in etf_symbols or isin.get(symbol, "").startswith("INF"):
        return True
    return symbol not in isin and bool(_DEAD_FUND.search(symbol))


def liquid_universe(bars: pd.DataFrame, top: int = 750, window: int = 126, min_days: int = 63) -> pd.DataFrame:
    """symbol x date flags: in the top ``top`` by median traded value over the ``window`` sessions BEFORE that date."""
    value = bars.pivot_table(index="event_time", columns="symbol", values="turnover_lacs", aggfunc="sum").sort_index()
    typical = value.rolling(window, min_periods=min_days).median().shift(1)
    return typical.rank(axis=1, ascending=False, method="first") <= top


def limit_day(bars: pd.DataFrame, bands=(2.0, 5.0, 10.0, 20.0), tolerance: float = 0.15) -> pd.Series:
    """True where the close sits on a circuit band: the day's high-low understates what the stock would have moved (R-14)."""
    move = (bars.close / bars.prev_close - 1) * 100
    at_band = pd.concat([(move.abs() - b).abs() <= tolerance for b in bands], axis=1).any(axis=1)
    pinned = ((move > 0) & (bars.close >= bars.high)) | ((move < 0) & (bars.close <= bars.low))
    return at_band & pinned
