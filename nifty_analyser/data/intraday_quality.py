"""Data-quality checks for intraday bars (T-164, KR8.1, R-25). Each check is a named function returning the offending rows, so a
seeded bad row can be proven caught by exactly its own test. `report` counts them and measures KR8.1."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.data.intraday_bars import CLOSING, IST, completeness, session_hours, slots

FROZEN_RUN = 3          # this many flat zero-volume bars in a row = a frozen (circuit or halted) stretch


def bad_ohlc(bars: pd.DataFrame) -> pd.DataFrame:
    """High below open, close or low; low above open, close or high; a non-positive price; a negative volume."""
    o, h, l, c = bars.open, bars.high, bars.low, bars.close
    wrong = (h < pd.concat([o, c, l], axis=1).max(axis=1)) | (l > pd.concat([o, c, h], axis=1).min(axis=1))
    wrong |= (pd.concat([o, h, l, c], axis=1) <= 0).any(axis=1) | (bars.volume < 0) | bars[["open", "high", "low", "close"]].isna().any(axis=1)
    return bars[wrong]


def outside_session(bars: pd.DataFrame, interval: str, special: dict | None = None) -> pd.DataFrame:
    """Bars whose start time is not a slot of that day's session."""
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    day, slot = t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M")
    ok = pd.Series([s in set(slots(interval, *session_hours(d, special))) for d, s in zip(day, slot)], index=bars.index)
    return bars[~ok]


def duplicates(bars: pd.DataFrame) -> pd.DataFrame:
    return bars[bars.duplicated(["symbol", "event_time"], keep=False)]


def missing(bars: pd.DataFrame, interval: str, special: dict | None = None, floor: float = 0.995) -> pd.DataFrame:
    """(symbol, day) pairs with fewer than `floor` of the expected bars."""
    c = completeness(bars.drop_duplicates(["symbol", "event_time"]), interval, special)
    return c[c.share < floor]


def frozen(bars: pd.DataFrame) -> pd.DataFrame:
    """Runs of at least FROZEN_RUN consecutive bars with open = high = low = close and no volume. One such bar is an illiquid
    minute; a run is a circuit or a halt, and any statistic over it describes the exchange, not the stock."""
    x = bars.sort_values(["symbol", "event_time"]).copy()
    x["flat"] = (x.open == x.high) & (x.high == x.low) & (x.low == x.close) & (x.volume == 0)
    day = pd.to_datetime(x.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    run = (x.flat != x.flat.groupby([x.symbol, day]).shift()).cumsum()
    size = x.groupby(run).flat.transform("size")
    return x[x.flat & (size >= FROZEN_RUN)].drop(columns="flat")


def kr81(bars5: pd.DataFrame, sessions: int = 60, floor: float = 0.995) -> dict:
    """KR8.1: names with at least `floor` of the expected 5-minute bars outside the closing three, over the last `sessions` sessions, counting each name only on days it traded."""
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    x = bars5.assign(day=t.dt.strftime("%Y-%m-%d"), slot=t.dt.strftime("%H:%M")).drop_duplicates(["symbol", "event_time"])
    last = sorted(x.day.unique())[-sessions:]
    x = x[x.day.isin(last) & ~x.slot.isin(CLOSING)]
    per_day = len(slots("5m")) - len(CLOSING)
    got = x.groupby("symbol").size()
    active = x.groupby("symbol").day.nunique()                     # days the name traded at all: a new listing is not a gappy feed
    share = (got / (per_day * active)).clip(upper=1.0)
    strict = (got / (per_day * len(last))).clip(upper=1.0)         # every one of the sessions counts, listed or not
    return {"sessions": len(last), "names": int(len(share)), "names_at_floor": int((share >= floor).sum()),
            "names_at_floor_all_sessions": int((strict >= floor).sum()), "names_listed_under_all_sessions": int((active < len(last)).sum()), "floor": floor}


def report(bars: pd.DataFrame, interval: str, special: dict | None = None) -> dict:
    return {"rows": int(len(bars)), "bad_ohlc": len(bad_ohlc(bars)), "outside_session": len(outside_session(bars, interval, special)),
            "duplicates": len(duplicates(bars)), "pairs_missing_bars": len(missing(bars, interval, special)), "frozen_bars": len(frozen(bars))}


def continuity_bps(bars: pd.DataFrame, minutes: int) -> dict:
    """How far a bar's close is from the next bar's open inside a session, in basis points. Real continuous trading gives about 1 bp on large caps; a data set whose
    open and close are noisy shows 10 or more, and any rule that reads a candle body or a close-to-close return on it measures that noise (T-207, B-84)."""
    b = bars.sort_values(["symbol", "event_time"]).copy()
    day = pd.to_datetime(b.event_time).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
    g = b.groupby([b.symbol, day])
    nxt_open, nxt_t = g.open.shift(-1), g.event_time.shift(-1)
    ok = (nxt_t - b.event_time) == pd.Timedelta(minutes=minutes)
    x = ((nxt_open / b.close - 1).abs() * 1e4)[ok]
    return {"pairs": int(len(x)), "median_bps": round(float(x.median()), 2) if len(x) else None, "p95_bps": round(float(x.quantile(0.95)), 1) if len(x) else None}
