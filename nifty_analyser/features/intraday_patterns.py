"""Candlestick detectors (T-183, IF-09). Definitions and thresholds are fixed in docs/PATTERNS.md before any study (docs/INTRADAY_RULE.md).

Look-ahead safe: a flag at bar t reads bars up to t only; the size yardstick is the mean high-low range of the 20 bars before t
(same symbol, across days). A pattern never spans two sessions. Colour and shape only: no context, no direction claim.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ATR_BARS = 20
PATTERNS = ["doji", "dragonfly_doji", "hammer", "shooting_star", "bull_marubozu", "bear_marubozu", "bull_engulfing", "bear_engulfing",
            "bull_harami", "bear_harami", "piercing", "dark_cloud", "morning_star", "evening_star", "three_soldiers", "three_crows",
            "inside_bar", "outside_bar", "nr4", "nr7"]


def _prep(g: pd.DataFrame) -> dict:
    o, h, l, c = (g[k].to_numpy(float) for k in ("open", "high", "low", "close"))
    rng, atr = h - l, g["_atr"].to_numpy(float)
    return {"o": o, "h": h, "l": l, "c": c, "rng": rng, "atr": atr, "body": np.abs(c - o), "up": h - np.maximum(o, c), "lo": np.minimum(o, c) - l}


def _prev(a: np.ndarray, k: int) -> np.ndarray:
    out = np.full_like(a, np.nan, dtype=float)
    out[k:] = a[:-k] if k else a
    return out


def _detect_one(g: pd.DataFrame) -> pd.DataFrame:
    d = _prep(g)
    o, h, l, c, rng, atr, body, up, lo = (d[k] for k in ("o", "h", "l", "c", "rng", "atr", "body", "up", "lo"))
    o1, h1, l1, c1, b1 = (_prev(d[k], 1) for k in ("o", "h", "l", "c", "body"))
    o2, c2, b2 = _prev(o, 2), _prev(c, 2), _prev(body, 2)
    bull, bear = c > o, c < o
    bull1, bear1, bull2, bear2 = c1 > o1, c1 < o1, c2 > o2, c2 < o2
    big = lambda b: b >= 0.5 * atr                      # noqa: E731  a body of at least half the usual bar range
    with np.errstate(invalid="ignore"):
        small_body = body <= 0.1 * rng
        mid1, mid2 = (o1 + c1) / 2, (o2 + c2) / 2
        f = {
            "doji": small_body & (rng >= 0.3 * atr),
            "dragonfly_doji": small_body & (lo >= 0.6 * rng) & (up <= 0.1 * rng) & (rng >= 0.3 * atr),
            "hammer": (body > 0.1 * rng) & (lo >= 2 * body) & (up <= 0.1 * rng) & (rng >= 0.5 * atr),
            "shooting_star": (body > 0.1 * rng) & (up >= 2 * body) & (lo <= 0.1 * rng) & (rng >= 0.5 * atr),
            "bull_marubozu": bull & (body >= 0.9 * rng) & (rng >= 0.8 * atr),
            "bear_marubozu": bear & (body >= 0.9 * rng) & (rng >= 0.8 * atr),
            "bull_engulfing": bear1 & bull & (o <= c1) & (c >= o1) & (body > b1) & big(body),
            "bear_engulfing": bull1 & bear & (o >= c1) & (c <= o1) & (body > b1) & big(body),
            "bull_harami": bear1 & bull & (o >= c1) & (c <= o1) & (body < b1) & big(b1),
            "bear_harami": bull1 & bear & (o <= c1) & (c >= o1) & (body < b1) & big(b1),
            "piercing": bear1 & bull & big(b1) & (o <= c1) & (c > mid1) & (c < o1),
            "dark_cloud": bull1 & bear & big(b1) & (o >= c1) & (c < mid1) & (c > o1),
            "morning_star": bear2 & bull & big(b2) & (b1 <= 0.3 * b2) & (np.maximum(o1, c1) < c2) & (c > mid2),
            "evening_star": bull2 & bear & big(b2) & (b1 <= 0.3 * b2) & (np.minimum(o1, c1) > c2) & (c < mid2),
            "three_soldiers": bull & bull1 & bull2 & (c > c1) & (c1 > c2) & (o >= o1) & (o <= c1) & (o1 >= o2) & (o1 <= c2)
            & big(body) & big(b1) & big(b2) & (up <= 0.3 * body),
            "three_crows": bear & bear1 & bear2 & (c < c1) & (c1 < c2) & (o <= o1) & (o >= c1) & (o1 <= o2) & (o1 >= c2)
            & big(body) & big(b1) & big(b2) & (lo <= 0.3 * body),
            "inside_bar": (h <= h1) & (l >= l1) & ((h < h1) | (l > l1)),
            "outside_bar": (h > h1) & (l < l1),
            "nr4": rng < np.minimum.reduce([_prev(rng, k) for k in (1, 2, 3)]),
            "nr7": rng < np.minimum.reduce([_prev(rng, k) for k in range(1, 7)]),
        }
    return pd.DataFrame({k: np.asarray(v, bool) for k, v in f.items()}, index=g.index)


def detect(bars: pd.DataFrame) -> pd.DataFrame:
    """Bars with columns symbol, event_time, open, high, low, close (completed bars of one interval) -> one boolean column per
    pattern, same index. Rows without 20 earlier bars for the yardstick are False for every size-tested pattern."""
    b = bars.sort_values(["symbol", "event_time"]).copy()
    b["_atr"] = (b["high"] - b["low"]).groupby(b["symbol"], sort=False).transform(
        lambda r: r.shift(1).rolling(ATR_BARS, min_periods=ATR_BARS).mean())
    day = pd.to_datetime(b["event_time"]).dt.date
    parts = [_detect_one(g) for _, g in b.groupby([b["symbol"], day], sort=False)]
    if not parts:
        return pd.DataFrame(False, index=bars.index, columns=PATTERNS)
    return pd.concat(parts).reindex(bars.index)[PATTERNS].fillna(False).astype(bool)
