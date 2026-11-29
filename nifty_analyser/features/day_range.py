"""Next-session high-low range: target and the inputs known at the previous close."""
import numpy as np
import pandas as pd

EPS = 1e-6
FEATURES = ["rng_prev", "rng_atr", "rng_ewma_rel", "rng_gap", "rng_close_pos"]


def range_frame(bars: pd.DataFrame) -> pd.DataFrame:
    """Per (instrument, day): `next_range` = log(high/low) of the following session, three simple forecasts of it
    (previous range, ATR(14) as a fraction of price, EWMA of ranges) and a few features. Only `next_range` looks ahead."""
    parts = []
    for iid, g in bars.sort_values(["instrument_id", "event_time"]).groupby("instrument_id", sort=False):
        rng = np.log(g.high / g.low).clip(lower=0)
        prev_close = g.close.shift(1)
        true_range = pd.concat([g.high - g.low, (g.high - prev_close).abs(), (g.low - prev_close).abs()], axis=1).max(axis=1)
        out = g[["instrument_id", "event_time"]].copy()
        out["next_range"] = rng.shift(-1)
        out["base_prev"] = rng.clip(lower=EPS)
        out["base_atr"] = (true_range.rolling(14, min_periods=14).mean() / g.close).clip(lower=EPS)
        out["base_ewma"] = rng.ewm(alpha=0.06, min_periods=20).mean().clip(lower=EPS)
        out["rng_prev"] = np.log(out.base_prev / out.base_ewma + EPS)
        out["rng_atr"] = np.log(out.base_atr / out.base_ewma)
        out["rng_ewma_rel"] = np.log(out.base_ewma / out.base_ewma.rolling(252, min_periods=120).median())
        out["rng_gap"] = np.abs(np.log(g.open / prev_close)) / out.base_ewma
        out["rng_close_pos"] = ((g.close - g.low) / (g.high - g.low).replace(0, np.nan)).fillna(0.5)
        parts.append(out)
    return pd.concat(parts, ignore_index=True)
