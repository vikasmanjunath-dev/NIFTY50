"""Live feed adapter and snapshot publisher for the intraday state table (T-181, KR8.6, D-014).

One interface, `Feed.poll(now)`: the completed 5-minute bars of today for the tracked names, nothing else. Yahoo polling is the only live source wired in (free,
no credential, local only). A broker feed would be a second class behind the same call; whoever holds that credential is the owner's decision (D-011, T-160),
so none is built here. A failed poll never overwrites a good table with an empty one: the previous file stays and the error is counted.

`Publisher.step(now)` polls, builds the state table as of `now`, and writes it atomically (temp file, then rename) so a reader never sees half a file.
`due(now)` is the next time to poll: DELAY seconds after the next 5-minute boundary, so a bar is picked up a few seconds after it completes."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Protocol

import pandas as pd

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import intraday_bars as ib

from nifty_analyser.features import intraday_state as st

IST = "Asia/Kolkata"
STEP = pd.Timedelta(minutes=5)
DELAY = pd.Timedelta(seconds=3)
COLS = ["symbol", "event_time", "open", "high", "low", "close", "volume"]


class Feed(Protocol):
    name: str

    def poll(self, now: pd.Timestamp) -> pd.DataFrame:
        """Completed 5-minute bars of the session containing `now`, columns COLS. Raises on a failed fetch."""


class ReplayFeed:
    """Releases stored bars as the clock reaches their end: what the live feed would have returned at `now`. Used for tests and shakedowns."""
    name = "replay"

    def __init__(self, bars_today: pd.DataFrame):
        self.bars = bars_today[COLS].drop_duplicates(["symbol", "event_time"])

    def poll(self, now: pd.Timestamp) -> pd.DataFrame:
        return self.bars[pd.to_datetime(self.bars.event_time).dt.tz_convert(IST) + STEP <= pd.Timestamp(now).tz_convert(IST)].copy()


class YahooFeed:
    """Five-minute bars for today from Yahoo through the same fetch, clean and completeness rules as the stored history."""
    name = "yahoo"

    def __init__(self, symbols: list[str], download=None):
        self.symbols = symbols
        self._download = download

    def poll(self, now: pd.Timestamp) -> pd.DataFrame:
        from scripts import fetch_intraday_yahoo as fy          # imported on use: the script pulls in the network libraries
        get = self._download or fy.download
        df = fy.clean(get(self.symbols, "5m", "1d"))
        now = pd.Timestamp(now).tz_convert(IST)
        df = fy.complete_only(df, "5m", now)
        today = now.strftime("%Y-%m-%d")
        return df[pd.to_datetime(df.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d") == today][COLS]


def due(now: pd.Timestamp) -> pd.Timestamp:
    """The next poll time strictly after `now`: three seconds past a 5-minute boundary."""
    now = pd.Timestamp(now).tz_convert(IST)
    boundary = now.floor("5min")
    t = boundary + DELAY
    return t if t > now else boundary + STEP + DELAY


def write_atomic(df: pd.DataFrame, path: Path) -> None:
    path = Path(path)
    tmp = path.with_name(path.name + f".{os.getpid()}.tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, path)


class Publisher:
    def __init__(self, feed: Feed, ctx: st.Context, out: Path, actions: pd.DataFrame | None = None):
        self.feed, self.ctx, self.out = feed, ctx, Path(out)
        self.errors = 0
        self.actions = ib.action_factors(DATA_RAW_DIR / "corporate_actions.json") if actions is None else actions
        self.last_error: str | None = None
        self.latencies: list[float] = []

    def step(self, now: pd.Timestamp) -> dict:
        """Poll once and publish. Returns what happened; never raises on a feed failure."""
        now = pd.Timestamp(now).tz_convert(IST)
        t0 = time.perf_counter()
        try:
            bars = self.feed.poll(now)
        except Exception as exc:                     # network, parse, rate limit: keep the last good table
            self.errors += 1
            self.last_error = f"{type(exc).__name__}: {str(exc)[:120]}"
            return {"published": False, "reason": "feed error", "error": self.last_error}
        if bars is None or bars.empty:
            return {"published": False, "reason": "no completed bars yet"}
        table = st.snapshot(self.ctx, bars, now)
        if table.empty:
            return {"published": False, "reason": "no names with a completed bar"}
        since = None if self.ctx.history.empty else str(pd.to_datetime(self.ctx.history.event_time).max().tz_convert(ib.IST).date())
        table = ib.blank_unverified(table, self.ctx.day, self.actions, since=since)
        write_atomic(table, self.out)
        compute = time.perf_counter() - t0
        newest = table.bar_end.max()
        latency = (now - newest).total_seconds() + compute      # seconds from the bar completing to the table being readable
        self.latencies.append(latency)
        return {"published": True, "names": int(len(table)), "bar_end": str(newest), "stale_names": int(table.stale.sum()), "latency_s": round(latency, 2)}
