"""Trend state per timeframe and a cross-timeframe alignment score (T-186, IF-13, IF-14). Descriptive context, never a signal (D-013).

State of a completed bar: +1 if close is above its 20-bar EMA and the EMA is rising, -1 if below and falling, else 0 (NaN until 20
bars exist; the EMA runs across days per stock). Alignment = mean of the available states at the bar's completion, using only higher
bars already completed then (daily: only earlier sessions). Needs >= 3 timeframes, else NaN. Classes: up >= 0.75, down <= -0.75, else mixed.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

EMA_N = 20
MIN_TF = 3
UP, DOWN = 0.75, -0.75
MINUTES = {"3m": 3, "5m": 5, "15m": 15}


def trend_state(bars: pd.DataFrame, minutes: int) -> pd.DataFrame:
    """Completed bars (symbol, event_time = bar start, close) -> symbol, done (completion time), state."""
    b = bars.sort_values(["symbol", "event_time"])
    ema = b.groupby("symbol", sort=False)["close"].transform(lambda s: s.ewm(span=EMA_N, adjust=False, min_periods=EMA_N).mean())
    rising = ema > ema.groupby(b["symbol"], sort=False).shift(1)
    falling = ema < ema.groupby(b["symbol"], sort=False).shift(1)
    state = pd.Series(np.where(ema.isna(), np.nan, np.where((b["close"] > ema) & rising, 1.0, np.where((b["close"] < ema) & falling, -1.0, 0.0))), index=b.index)
    return pd.DataFrame({"symbol": b["symbol"], "event_time": b["event_time"], "done": pd.to_datetime(b["event_time"]) + pd.Timedelta(minutes=minutes), "state": state})


def daily_state(daily: pd.DataFrame) -> pd.DataFrame:
    """Daily bars (symbol, event_time = date, close) -> state usable from the end of that date (23:59 IST), never the same session."""
    s = trend_state(daily, 0)
    s["done"] = pd.to_datetime(daily.loc[s.index, "event_time"]).dt.tz_convert("Asia/Kolkata").dt.normalize() + pd.Timedelta(hours=23, minutes=59)
    return s


def alignment(base: pd.DataFrame, base_minutes: int, others: dict[str, pd.DataFrame], daily: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per base bar (symbol, event_time): its own state, each other timeframe's latest completed state, n_tf, score, cls."""
    left = trend_state(base, base_minutes).rename(columns={"state": f"s_{base_minutes}m"}).sort_values("done")
    cols = [f"s_{base_minutes}m"]
    frames = {f"s_{k}": trend_state(v, MINUTES[k]) for k, v in others.items()}
    if daily is not None:
        frames["s_daily"] = daily_state(daily)
    for name, st in frames.items():
        right = st.dropna(subset=["state"]).sort_values("done")[["symbol", "done", "state"]].rename(columns={"state": name, "done": "_d"})
        left = pd.merge_asof(left, right, left_on="done", right_on="_d", by="symbol", direction="backward").drop(columns="_d")
        cols.append(name)
    n = left[cols].notna().sum(axis=1)
    left["n_tf"], left["score"] = n, left[cols].mean(axis=1).where(n >= MIN_TF)
    left["cls"] = np.where(left["score"].isna(), None, np.where(left["score"] >= UP, "up", np.where(left["score"] <= DOWN, "down", "mixed")))
    return left.drop(columns="done").sort_values(["symbol", "event_time"]).reset_index(drop=True)
