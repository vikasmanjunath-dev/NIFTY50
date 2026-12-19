"""Intraday volume profile per stock and 5-minute slot (T-171, KR8.2, KR8.5): the usual volume in each slot and how much it varies.

For a given `day` the profile uses only sessions strictly before it (the last `window`, default 60), so it is known before the open.
Two views per (symbol, slot): the raw slot volume (median and MAD) and the slot's share of the day's volume up to 15:10, the part of the
session that is complete on almost every name-day. A session counts toward the share only if all of those slots are present (a gap would
understate the total and inflate every share); a slot's raw volume uses every earlier session that has that slot.
Measured 2026-12-20 on the Yahoo store: the 09:15 five-minute bar has zero volume on 96.6% of name-days (the opening-auction and first-minute volume is
missing), and summed 5-minute volume is a median 95.3% of NSE's daily volume. `usable` is False for such slots; nothing may read a profile value there.
MAD is scaled by 1.4826 so it estimates a standard deviation for roughly normal data."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.data.intraday_bars import CLOSING, IST, slots

MAD_SCALE = 1.4826
ZERO_LIMIT = 0.2    # a slot with no volume on more than this share of sessions is a feed gap, not a quiet slot
BODY = [s for s in slots("5m") if s not in CLOSING]       # 09:15 .. 15:10, 72 slots


def _prepare(bars5: pd.DataFrame) -> pd.DataFrame:
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    return bars5.assign(day=t.dt.strftime("%Y-%m-%d"), slot=t.dt.strftime("%H:%M")).drop_duplicates(["symbol", "event_time"])[["symbol", "day", "slot", "volume"]]


def profile(bars5: pd.DataFrame, day, window: int = 60, min_days: int = 20) -> pd.DataFrame:
    """symbol, slot, median_volume, mad_volume, median_share, mad_share, days (sessions behind the share), volume_days (sessions behind the volume).
    Names with fewer than `min_days` usable sessions for a column get NaN there."""
    day = str(pd.Timestamp(day).date())
    x = _prepare(bars5)
    x = x[x.day < day]
    keep = sorted(x.day.unique())[-window:]
    x = x[x.day.isin(keep)]
    vol = x.groupby(["symbol", "slot"]).volume
    out = pd.DataFrame({"median_volume": vol.median(), "mad_volume": vol.apply(lambda s: (s - s.median()).abs().median() * MAD_SCALE),
                        "volume_days": vol.size(), "zero_share": vol.apply(lambda s: float((s == 0).mean()))})
    body = x[x.slot.isin(BODY)]
    full = body.groupby(["symbol", "day"]).slot.nunique()
    full = full[full == len(BODY)].reset_index()[["symbol", "day"]]
    b = body.merge(full, on=["symbol", "day"])
    total = b.groupby(["symbol", "day"]).volume.transform("sum")
    b = b.assign(share=(b.volume / total).where(total > 0))
    sh = b.groupby(["symbol", "slot"]).share
    out["median_share"] = sh.median()
    out["mad_share"] = sh.apply(lambda s: (s - s.median()).abs().median() * MAD_SCALE)
    out["days"] = sh.count()
    out = out.reset_index()
    for col in ("median_volume", "mad_volume"):
        out.loc[out.volume_days < min_days, col] = float("nan")
    for col in ("median_share", "mad_share"):
        out.loc[out.days.fillna(0) < min_days, col] = float("nan")
    out["days"] = out["days"].fillna(0).astype(int)
    out["usable"] = out.zero_share <= ZERO_LIMIT
    return out
