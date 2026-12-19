"""Look-ahead check (T-178, R-21): a feature at bar t may use only bars complete at t.

`check(feature, bars, interval, cuts)`: `feature(bars) -> DataFrame[symbol, event_time, value...]` is computed on the full history and again on history
cut after each chosen bar; the value at the cut bar must be identical in both. Any difference means the feature read the future."""
from __future__ import annotations

import numpy as np
import pandas as pd


def check(feature, bars: pd.DataFrame, cuts: int = 20, seed: int = 0, atol: float = 1e-9) -> dict:
    """-> {'checked': n, 'leaks': [(event_time, column), ...]}. `cuts` bar times are drawn from the data (reproducible)."""
    full = feature(bars).set_index(["symbol", "event_time"]).sort_index()
    times = np.sort(bars.event_time.unique())
    pick = np.random.default_rng(seed).choice(times, size=min(cuts, len(times)), replace=False)
    leaks, checked = [], 0
    for t in pick:
        part = feature(bars[bars.event_time <= t]).set_index(["symbol", "event_time"]).sort_index()
        row = part[part.index.get_level_values("event_time") == t]
        if row.empty:
            continue
        ref = full.loc[row.index]
        for col in row.columns:
            a, b = row[col].to_numpy(float), ref[col].to_numpy(float)
            same = np.isclose(a, b, atol=atol, equal_nan=True)
            checked += 1
            if not same.all():
                leaks.append((pd.Timestamp(t), col))
    return {"checked": checked, "leaks": leaks}
