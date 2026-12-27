"""Stored 5-minute bars as cubes (session x slot x stock) for the replay cards. Delayed stored data, never live.

"Usual" is the median of the previous 60 stored sessions for the same stock and 5-minute slot, at least 20 of them, today excluded.
Only bars completed by the chosen time are read for the chosen day."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import action_factors
from nifty_analyser.desk.core import IST, NoData, Store, param, stock_link
from nifty_analyser.desk.session import regime

SLOTS, OPEN = 75, 9 * 60 + 15
WINDOW, FLOOR = 60, 20
BREAK = 0.4           # a session-to-session move this large is a split or a change of feed, not trading
CLOSING = 72          # the bar starting 15:15
DAY = param("day", "Session", "", "date")
AT = param("at", "As of time (HH:MM)", "", "text")


def clock(slots: int) -> str:
    """The time at which the first `slots` bars are complete."""
    m = OPEN + 5 * slots
    return f"{m // 60:02d}:{m % 60:02d}"


class Cube:
    def __init__(self, frame: pd.DataFrame):
        local = frame.event_time.dt.tz_convert(IST).dt.tz_localize(None).to_numpy()
        dates = local.astype("datetime64[D]")
        slot = ((local - dates) // np.timedelta64(1, "m") - OPEN) // 5
        ok = (slot >= 0) & (slot < SLOTS)
        frame, dates, slot = frame[ok], dates[ok], slot[ok].astype(int)
        days, di = np.unique(dates, return_inverse=True)
        ni, names = pd.factorize(frame.symbol, sort=True)
        self.days, self.names = [str(d) for d in days], list(names)
        ix = (di, slot, ni)                       # a repeated bar keeps its last copy
        for col in ("open", "high", "low", "close", "volume"):
            a = np.full((len(self.days), SLOTS, len(self.names)), np.nan, dtype="float32")
            a[ix] = frame[col].to_numpy("float32")
            setattr(self, col, a)
        self.day_close = pd.DataFrame([pd.DataFrame(day).ffill().iloc[-1] for day in self.close]).ffill().to_numpy("float32")


def cube(store: Store) -> Cube:
    files = sorted((store.raw / "intraday_bars" / "interval=5m").glob("*.parquet"))[-5:]
    if not files:
        raise NoData("No 5-minute bars are stored on this computer.")
    stamp = tuple((f.name, f.stat().st_mtime_ns) for f in files)
    hit = store._cache.get("cube")
    if not hit or hit[0] != stamp:
        frame = pd.concat([pd.read_parquet(f, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"]) for f in files], ignore_index=True)
        hit = store._cache["cube"] = (stamp, Cube(frame))
    return hit[1]


def quiet_median(a: np.ndarray, axis=0) -> np.ndarray:
    """np.nanmedian without its warnings and much faster on the cubes: sorting puts the gaps last (B-301)."""
    if axis is None:
        a, axis = np.ravel(a), 0
    ordered = np.sort(a, axis=axis)
    n = np.expand_dims((~np.isnan(a)).sum(axis=axis), axis)
    low = np.take_along_axis(ordered, np.maximum(n - 1, 0) // 2, axis=axis)
    high = np.take_along_axis(ordered, n // 2 if a.shape[axis] else n, axis=axis)
    return np.squeeze(np.where(n > 0, (low + high) / 2, np.nan), axis=axis)


class View:
    """One session as it stood after `n` completed bars, beside the usual for each stock and slot."""

    def __init__(self, c: Cube, i: int, n: int, factors: dict | None = None):
        self.day, self.n, self.names, self.cube, self.i = c.days[i], n, c.names, c, i
        past = slice(max(i - WINDOW, 0), i)
        if i < FLOOR:
            raise NoData(f"{FLOOR} earlier sessions are needed to say what is usual; {c.days[i]} has {i}.")
        for col in ("open", "high", "low", "close", "volume"):
            setattr(self, col, getattr(c, col)[i, :n, :])
        self.past_days = i - past.start
        rng = (c.high[past] - c.low[past]) / c.open[past]
        vol = np.where(c.volume[past] > 0, c.volume[past], np.nan)
        # sessions before a break in the price level are another share count (or another instrument): not this stock's usual
        closes = c.day_close[past.start:i]
        with np.errstate(invalid="ignore", divide="ignore"):
            now_first = pd.DataFrame(c.close[i, :n, :]).bfill().iloc[0].to_numpy("float32")
            jump = np.abs(np.vstack([closes[1:], now_first]) / closes - 1) > BREAK
        since = np.where(jump.any(axis=0), len(closes) - np.argmax(jump[::-1], axis=0), 0)
        old = np.arange(len(closes))[:, None] < since
        rng = np.where(old[:, None, :], np.nan, rng)
        vol = np.where(old[:, None, :], np.nan, vol)
        thin = (~np.isnan(rng)).sum(axis=0) < FLOOR
        self.usual_range = np.where(thin, np.nan, quiet_median(rng))        # slot x name
        self.usual_volume = np.where((~np.isnan(vol)).sum(axis=0) < FLOOR, np.nan, quiet_median(vol))
        # from 15:15 the bars changed with the closing auction, so only sessions under the same rules count there
        same = np.array([regime(d) == regime(c.days[i]) for d in c.days[past]])
        if same.sum() < FLOOR:
            self.usual_range[CLOSING:], self.usual_volume[CLOSING:] = np.nan, np.nan
        else:
            self.usual_range[CLOSING:] = quiet_median(rng[same][:, CLOSING:])
            self.usual_volume[CLOSING:] = quiet_median(vol[same][:, CLOSING:])
        self.usual_range = np.where(self.usual_range > 0, self.usual_range, np.nan)[:n]      # a frozen price has no usual
        self.mad_volume = quiet_median(np.abs(vol - self.usual_volume))[:n]
        self.usual_volume = self.usual_volume[:n]
        with np.errstate(invalid="ignore", divide="ignore"):
            self.range_x = (self.high - self.low) / self.open / self.usual_range
            self.volume_x = np.where(self.volume > 0, self.volume, np.nan) / self.usual_volume
        # the close of the previous session
        prev = pd.DataFrame(c.close[i - 1]).ffill().iloc[-1].to_numpy("float32").copy()
        self.prev_close = prev
        for symbol, factor in (factors or {}).items():          # a split, bonus or dividend taking effect today is not a move
            if symbol in self.names:
                prev[self.names.index(symbol)] *= factor
        self.last = pd.DataFrame(self.close).ffill().iloc[-1].to_numpy("float32")
        self.day_open = pd.DataFrame(self.open).bfill().iloc[0].to_numpy("float32")

    def idx(self, symbol: str) -> int:
        try:
            return self.names.index(symbol)
        except ValueError:
            raise NoData(f"No 5-minute bars are stored for {symbol}.") from None

    @property
    def asof(self) -> str:
        return f"{self.day} {clock(self.n)} (stored bars, not live)"


def view(store: Store, day: str = "", at: str = "") -> View:
    c = cube(store)
    today = str(store.now.date())
    days = [d for d in c.days if d <= today]
    if not days:
        raise NoData("No 5-minute bars are stored up to today.")
    day = day or days[-1]
    if day not in days:
        raise NoData(f"No 5-minute bars are stored for {day}. Stored: {days[0]} to {days[-1]}.")
    i = c.days.index(day)
    present = np.flatnonzero((~np.isnan(c.close[i])).mean(axis=1) > 0.2)
    if not len(present):
        raise NoData(f"Too few bars are stored for {day}.")
    n = int(present[-1]) + 1
    if str(at).strip():
        try:
            h, m = (int(x) for x in str(at).split(":"))
        except ValueError:
            raise NoData("Write the time as HH:MM, for example 09:30.") from None
        n = min(n, (h * 60 + m - OPEN) // 5)
    if day == today:
        now = store.now
        n = min(n, (now.hour * 60 + now.minute - OPEN) // 5)      # only bars that have finished
    if n < 1:
        raise NoData("No bar has completed by that time.")
    return View(c, i, n, ex_factors(store, day))


def ex_factors(store: Store, day: str) -> dict[str, float]:
    """symbol -> factor restating the previous close for corporate actions effective on `day` (unknown ratios give NaN: no comparison)."""
    path = store.raw / "corporate_actions.json"
    if not path.exists():
        return {}
    f = action_factors(path)
    out: dict[str, float] = {}
    for r in f[pd.to_datetime(f.ex_date).dt.strftime("%Y-%m-%d") == day].itertuples():
        s = str(r.symbol).split(":")[-1]
        out[s] = out.get(s, 1.0) * r.factor
    return out


def mean(a: np.ndarray, axis=0) -> np.ndarray:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return np.nanmean(a, axis=axis)


def link(v: View, j: int) -> dict:
    return stock_link(v.names[j])
