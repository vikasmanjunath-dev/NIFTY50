"""How far a stock moved around each kind of past event, against its ordinary two-session move (T-283).

The move runs from the close before the event date to the close of the next session. A date that is not a session
counts from the last close before it. Sizes only: no direction is implied."""
from __future__ import annotations

import numpy as np
import pandas as pd

MIN_EVENTS = 4


def _moves(close: pd.Series) -> pd.Series:
    """|close two sessions on from the previous close|, labelled by the session it starts in."""
    return (close.shift(-1) / close.shift(1) - 1).abs()


def around(close: pd.Series, dates, draws: int = 2000, seed: int = 0) -> dict:
    """`close` indexed by session date (no time zone). Median move with a 90% interval, or why there is none."""
    move = _moves(close)
    picked = []
    for d in sorted({pd.Timestamp(x).normalize() for x in dates}):
        i = close.index.searchsorted(d)          # the event session, or the first after a closed day
        if 0 < i < len(close) - 1 and (close.index[i] - d).days <= 5 and np.isfinite(move.iloc[i]):
            picked.append(float(move.iloc[i]))
    out = {"n": len(picked), "usual": float(move.median()) if move.notna().any() else None}
    if len(picked) < MIN_EVENTS:
        return out | {"reason": f"only {len(picked)} such events; {MIN_EVENTS} are needed"}
    x = np.array(picked)
    boot = np.median(np.random.default_rng(seed).choice(x, (draws, len(x))), axis=1)
    return out | {"median": float(np.median(x)), "low": float(np.quantile(boot, 0.05)), "high": float(np.quantile(boot, 0.95))}


def event_moves(close: pd.Series, events: dict[str, list], **kwargs) -> dict[str, dict]:
    """One entry per kind of event that has happened at all."""
    return {kind: around(close, dates, **kwargs) for kind, dates in events.items() if len(dates)}
