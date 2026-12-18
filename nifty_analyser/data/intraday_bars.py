"""Session calendar and bar schema for intraday equity bars (T-161, KR8.1, R-21).

NSE cash session 09:15-15:30 IST = 375 minutes. A bar is stamped at its start, so the last 1m bar is 15:29, the last 5m bar 15:25.
Special sessions (Muhurat, half days) are passed in as {date: (open, close)} so nothing here guesses a holiday; days with no bars are
simply not sessions. 3m bars do not exist at Yahoo: build them from 1m with `resample`."""
from __future__ import annotations

import pandas as pd

IST = "Asia/Kolkata"
OPEN, CLOSE = "09:15", "15:30"
INTERVALS = {"1m": 1, "3m": 3, "5m": 5, "15m": 15}
COLS = ["symbol", "event_time", "open", "high", "low", "close", "volume"]


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def slots(interval: str, open_: str = OPEN, close: str = CLOSE) -> list[str]:
    """Bar start times 'HH:MM' of one session, in order."""
    step = INTERVALS[interval]
    return [f"{t // 60:02d}:{t % 60:02d}" for t in range(_minutes(open_), _minutes(close), step)]


def expected_bars(interval: str, open_: str = OPEN, close: str = CLOSE) -> int:
    return len(slots(interval, open_, close))


def session_hours(day, special: dict | None = None) -> tuple[str, str]:
    """(open, close) of a session; `special` maps 'YYYY-MM-DD' to (open, close) for Muhurat or half days."""
    return (special or {}).get(str(pd.Timestamp(day).date()), (OPEN, CLOSE))


def slot_of(event_time: pd.Series) -> pd.Series:
    """'HH:MM' of each bar start in IST."""
    t = pd.to_datetime(event_time)
    t = t.dt.tz_localize(IST) if t.dt.tz is None else t.dt.tz_convert(IST)
    return t.dt.strftime("%H:%M")


def resample(bars: pd.DataFrame, interval: str) -> pd.DataFrame:
    """Aggregate 1m bars to `interval` aligned to 09:15 (3m: 09:15, 09:18 ...). Per symbol; a bucket needs every minute that traded
    inside it, so a bucket with no 1m bar at all is dropped, never invented."""
    step = INTERVALS[interval]
    x = bars.copy()
    t = pd.to_datetime(x.event_time).dt.tz_convert(IST)
    mins = t.dt.hour * 60 + t.dt.minute - _minutes(OPEN)
    x["event_time"] = t.dt.floor("D") + pd.to_timedelta(_minutes(OPEN) + (mins // step) * step, unit="min")
    g = x.sort_values("event_time").groupby(["symbol", "event_time"], sort=True)
    out = g.agg(open=("open", "first"), high=("high", "max"), low=("low", "min"), close=("close", "last"), volume=("volume", "sum"))
    return out.reset_index()[COLS]


def completeness(bars: pd.DataFrame, interval: str, special: dict | None = None) -> pd.DataFrame:
    """Share of expected bars present per (symbol, day) -> columns symbol, day, bars, expected, share."""
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    d = bars.assign(day=t.dt.strftime("%Y-%m-%d")).groupby(["symbol", "day"]).size().rename("bars").reset_index()
    d["expected"] = [expected_bars(interval, *session_hours(day, special)) for day in d.day]
    d["share"] = (d.bars / d.expected).clip(upper=1.0)
    return d


def slot_presence(bars: pd.DataFrame) -> pd.Series:
    """Per start slot: share of (symbol, day) pairs that have a bar there. The closing slots show where a source runs thin (T-205)."""
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    key = bars.symbol + "|" + t.dt.strftime("%Y-%m-%d")
    pairs = key.nunique()
    return (bars.assign(slot=slot_of(bars.event_time), key=key).groupby("slot").key.nunique() / pairs).sort_index()


CLOSING = ("15:15", "15:20", "15:25")


def closing_complete(bars5: pd.DataFrame) -> pd.DataFrame:
    """T-205: per (symbol, day) whether all three closing 5m slots exist. Closing-phase features must carry this flag: 1m bars cannot
    refill older days (Yahoo keeps 7 sessions), so a day with a gap stays source-limited for good."""
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    x = bars5.assign(day=t.dt.strftime("%Y-%m-%d"), slot=t.dt.strftime("%H:%M"))
    x = x[x.slot.isin(CLOSING)].groupby(["symbol", "day"]).slot.nunique()
    out = (x == len(CLOSING)).rename("closing_complete").reset_index()
    every = bars5.assign(day=t.dt.strftime("%Y-%m-%d"))[["symbol", "day"]].drop_duplicates()
    return every.merge(out, how="left", on=["symbol", "day"]).fillna({"closing_complete": False}).astype({"closing_complete": bool})
