"""Trend state per timeframe and the 3m/5m/15m/daily alignment score (T-186, KR8.3). Descriptive context, not a signal (R-18).

Trend state of a bar series at its latest completed bar: +1 when the close is above the EMA(`span`) and the EMA is rising over `slope_bars`, -1 when
below and falling, 0 otherwise (mixed). Alignment = mean of the states across the timeframes given (range -1..+1; +-1 means all agree).
Only bars with event_time + interval <= asof are read, so a forming bar can never leak in."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.data.intraday_bars import INTERVALS

SPAN = 20
SLOPE_BARS = 3


def state(close: pd.Series, span: int = SPAN, slope_bars: int = SLOPE_BARS) -> int:
    """Trend state at the last value of `close` (oldest first). Fewer than span+slope bars -> 0."""
    if len(close) < span + slope_bars:
        return 0
    ema = close.ewm(span=span, adjust=False).mean()
    up, down = close.iloc[-1] > ema.iloc[-1] and ema.iloc[-1] > ema.iloc[-1 - slope_bars], close.iloc[-1] < ema.iloc[-1] and ema.iloc[-1] < ema.iloc[-1 - slope_bars]
    return 1 if up else -1 if down else 0


def completed(bars: pd.DataFrame, interval: str, asof: pd.Timestamp) -> pd.DataFrame:
    """Bars of one symbol that are complete at `asof`."""
    return bars[bars.event_time + pd.Timedelta(minutes=INTERVALS[interval]) <= asof].sort_values("event_time")


def alignment(frames: dict[str, pd.DataFrame], asof: pd.Timestamp) -> dict:
    """frames: timeframe -> one symbol's bars (daily bars may use '1d'). Returns {'states': {tf: -1|0|1}, 'score': float, 'agree': bool}."""
    states = {}
    for tf, df in frames.items():
        d = completed(df, tf, asof) if tf in INTERVALS else df[df.event_time <= asof].sort_values("event_time")
        states[tf] = state(d.close.reset_index(drop=True))
    vals = list(states.values())
    score = sum(vals) / len(vals) if vals else 0.0
    return {"states": states, "score": score, "agree": bool(vals) and len(set(vals)) == 1 and vals[0] != 0}
