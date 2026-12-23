"""Intraday state snapshot (T-179, KR8.6, KR8.5): one row per name describing where it stands at the last completed 5-minute bar at or before `asof`.

Everything is computed from completed bars only (bar start + 5 minutes <= asof) and from sessions before today, so the same call on the same
stored data gives the same table at replay time (T-193). Descriptive context, never a signal (D-013, R-18).

`prepare` does the slow once-a-session work (volume profile, average daily volume, previous close, history for patterns and trend);
`snapshot` is the fast per-bar part. Volume pace uses the feed's own volume throughout, so the missing opening-bar volume (B-80) cancels:
expected volume so far = average feed volume per session x median cumulative share through the same slot, over the earlier 60 sessions."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST, day_slot, slots
from nifty_analyser.features import intraday_patterns as pat
from nifty_analyser.features import intraday_trend as trend
from nifty_analyser.features import intraday_volume as vol
from nifty_analyser.features import intraday_vwap as vwap
from nifty_analyser.features.volume_clock import comparable_volume

STEP = pd.Timedelta(minutes=5)
SLOTS = slots("5m")
HISTORY_SESSIONS = 3          # earlier sessions kept for the pattern yardstick and the trend average
ADV_DAYS = 20
STALE = pd.Timedelta(minutes=10)


@dataclass
class Context:
    day: str
    cum_share: pd.DataFrame      # index symbol, columns slot: median share of the feed's session volume traded through that slot
    adv: pd.Series               # symbol -> average feed volume per session, previous ADV_DAYS sessions
    prev_close: pd.Series        # symbol -> last close of the previous session
    history: pd.DataFrame        # completed bars of the last HISTORY_SESSIONS sessions before `day`
    tags: pd.DataFrame           # symbol, segment, group, sector, liquidity
    share_sessions: pd.Series    # symbol -> sessions behind cum_share (up to 60)


def _day_slot(bars: pd.DataFrame) -> pd.DataFrame:
    day, slot = day_slot(bars.event_time)
    return bars.assign(day=day, slot=slot)


def prepare(bars5: pd.DataFrame, day, tags: pd.DataFrame) -> Context:
    """Once per session, before the open, from bars of earlier sessions only."""
    day = str(pd.Timestamp(day).date())
    x = comparable_volume(_day_slot(bars5.drop_duplicates(["symbol", "event_time"])))
    past = x[x.day < day]
    sessions = sorted(past.day.unique())
    daily = past.groupby(["symbol", "day"]).volume.sum().reset_index()
    adv = daily[daily.day.isin(sessions[-ADV_DAYS:])].groupby("symbol").volume.mean()
    last = past[past.day == sessions[-1]].sort_values("event_time").groupby("symbol").close.last() if sessions else pd.Series(dtype=float)
    keep = past[past.day.isin(sessions[-60:])]
    total = keep.groupby(["symbol", "day"]).volume.transform("sum")
    keep = keep.assign(share=(keep.volume / total).where(total > 0)).sort_values(["symbol", "day", "slot"])
    keep["cum"] = keep.groupby(["symbol", "day"]).share.cumsum()
    cum_share = keep.groupby(["symbol", "slot"]).cum.median().unstack("slot")
    hist = past[past.day.isin(sessions[-HISTORY_SESSIONS:])].drop(columns=["day", "slot"])
    share_sessions = keep[keep.share.notna()].groupby("symbol").day.nunique()
    return Context(day, cum_share, adv, last, hist, tags.set_index("symbol"), share_sessions)


def snapshot(ctx: Context, today: pd.DataFrame, asof) -> pd.DataFrame:
    """One row per name with a completed bar today at or before `asof` (tz-aware). Bars that complete after `asof` are ignored."""
    asof = pd.Timestamp(asof).tz_convert(IST)
    t = today.drop_duplicates(["symbol", "event_time"])
    done = pd.to_datetime(t.event_time).dt.tz_convert(IST) + STEP <= asof
    t = _day_slot(t[done]).query("day == @ctx.day").sort_values(["symbol", "event_time"])
    if t.empty:
        return pd.DataFrame()
    g = t.groupby("symbol")
    last = g.tail(1).set_index("symbol")
    out = pd.DataFrame(index=last.index)
    out["bar_end"] = last.event_time + STEP
    out["bars_today"] = g.size()
    out["stale_minutes"] = ((asof - out["bar_end"]) / pd.Timedelta(minutes=1)).round(1)
    out["stale"] = (asof - out["bar_end"]) > STALE
    out["open"], out["last_close"] = g.open.first(), last.close
    out["day_high"], out["day_low"] = g.high.max(), g.low.min()
    out["bar_high"], out["bar_low"] = last.high, last.low
    out["prev_close"] = ctx.prev_close.reindex(out.index)
    rng = out.day_high - out.day_low
    out["pos_in_range"] = ((out.last_close - out.day_low) / rng).where(rng > 0)
    out["ret"] = out.last_close / ctx.prev_close.reindex(out.index) - 1
    out["ret_open"] = out.last_close / out.open - 1
    b = vwap.bands(t.reset_index(drop=True), ks=(1.0,))
    b.index = t.reset_index(drop=True).symbol
    lastb = b.groupby(level=0).tail(1)
    out["vwap"] = lastb.vwap.reindex(out.index)
    out["vwap_dist"] = (out.last_close / out.vwap - 1)
    out["vwap_z"] = ((out.last_close - out.vwap) / lastb.sd.reindex(out.index)).where(lastb.sd.reindex(out.index) > 0)
    out["above_vwap"] = out.last_close > out.vwap
    out["cum_volume"] = comparable_volume(t).groupby("symbol").volume.sum()     # VWAP above keeps the opening bar when the feed gave it
    slot = last.slot.reindex(out.index)
    share = pd.Series([ctx.cum_share.at[s, sl] if s in ctx.cum_share.index and sl in ctx.cum_share.columns else np.nan for s, sl in zip(out.index, slot)], index=out.index)
    adv = ctx.adv.reindex(out.index)
    out["rvol"] = out.cum_volume / (adv * share)
    out["proj_volume"] = out.cum_volume / share
    out["hist_sessions"] = ctx.share_sessions.reindex(out.index).fillna(0).astype(int)
    allbars = pd.concat([ctx.history, t[ctx.history.columns]], ignore_index=True)
    flags = pat.detect(allbars)
    firing = flags.loc[allbars.groupby("symbol").tail(1).index]
    names = np.array(pat.PATTERNS)
    out["patterns"] = pd.Series([",".join(names[row]) for row in firing.to_numpy()], index=allbars.loc[firing.index, "symbol"].values)
    ts = trend.trend_state(allbars, 5)
    out["trend_5m"] = ts.groupby("symbol").tail(1).set_index("symbol").state.reindex(out.index)
    tag = ctx.tags.reindex(out.index)
    for col in ("segment", "group", "sector", "liquidity"):
        out[col] = tag[col]
    return out.reset_index().rename(columns={"index": "symbol"})
