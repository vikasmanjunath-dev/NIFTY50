"""Volume spike and absorption flags (T-177, KR8.2). Descriptive context only: no flag is a signal (R-18, D-013).

A bar is a spike when its volume is at least `Z` robust deviations above the stock's usual volume for that slot (profile from earlier sessions only).
Absorption = spike whose high-low range is no larger than the stock's median range for that slot: heavy trade, little movement.
Slots the volume profile marks unusable (feed gap, e.g. the 09:15 bar) never flag."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST

Z = 3.0


def flags(bars5_day: pd.DataFrame, prof: pd.DataFrame, range_median: pd.DataFrame | None = None, z: float = Z) -> pd.DataFrame:
    """One session's 5m bars -> symbol, event_time, volume_z, spike, absorption. `range_median`: symbol, slot, median_range (optional)."""
    x = bars5_day.copy()
    x["slot"] = pd.to_datetime(x.event_time).dt.tz_convert(IST).dt.strftime("%H:%M")
    x = x.merge(prof[["symbol", "slot", "median_volume", "mad_volume", "usable"]], how="left", on=["symbol", "slot"])
    ok = x.usable.fillna(False).astype(bool) & (x.mad_volume > 0)
    x["volume_z"] = np.where(ok, (x.volume - x.median_volume) / x.mad_volume, np.nan)
    x["spike"] = (x.volume_z >= z).fillna(False)
    x["absorption"] = False
    if range_median is not None:
        x = x.merge(range_median, how="left", on=["symbol", "slot"])
        x["absorption"] = x.spike & ((x.high - x.low) <= x.median_range)
    return x[["symbol", "event_time", "volume_z", "spike", "absorption"]]


def median_range(bars5: pd.DataFrame, day, window: int = 60) -> pd.DataFrame:
    """Median high-low range per (symbol, slot) over the `window` sessions strictly before `day`."""
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    x = bars5.assign(d=t.dt.strftime("%Y-%m-%d"), slot=t.dt.strftime("%H:%M"), rng=bars5.high - bars5.low)
    days = sorted(d for d in x.d.unique() if d < str(pd.Timestamp(day).date()))[-window:]
    return x[x.d.isin(days)].groupby(["symbol", "slot"]).rng.median().rename("median_range").reset_index()


def next_bar_expansion(bars5: pd.DataFrame, flagged: pd.DataFrame) -> pd.DataFrame:
    """For each spike: next bar's range divided by the spike bar's range (>1 = range expanded). Rows with no next bar or a zero range drop."""
    b = bars5.sort_values(["symbol", "event_time"]).copy()
    b["rng"] = b.high - b.low
    b["next_rng"] = b.groupby("symbol").rng.shift(-1)
    same_day = b.groupby("symbol").event_time.shift(-1).dt.date == b.event_time.dt.date
    b["ratio"] = np.where(same_day & (b.rng > 0), b.next_rng / b.rng, np.nan)
    out = flagged[flagged.spike].merge(b[["symbol", "event_time", "ratio"]], on=["symbol", "event_time"], how="left")
    return out.dropna(subset=["ratio"])[["symbol", "event_time", "ratio"]]
