"""Look-ahead guard for bar-level features (T-178, KR8.5, R-21): a feature value at a bar must be identical when the data is cut right there.

`truncation_check` picks cut bars, recomputes the feature on data up to and including each cut, and compares every row it returns with the
value the full-history run gave for the same row. Any difference means the value used information from after that bar. Rows align on
(symbol, event_time) when the feature returns those columns, else on the index of the input rows."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _aligned(out, bars: pd.DataFrame) -> pd.DataFrame:
    frame = out.to_frame("value") if isinstance(out, pd.Series) else pd.DataFrame(out).copy()
    if {"symbol", "event_time"} <= set(frame.columns):
        return frame.set_index(["symbol", "event_time"]).sort_index()
    frame.index = pd.MultiIndex.from_arrays([bars.symbol.reindex(frame.index).values, bars.event_time.reindex(frame.index).values])
    return frame.sort_index()


def truncation_check(feature, bars: pd.DataFrame, cuts: int = 8, seed: int = 0, rtol: float = 1e-9) -> dict:
    """`feature(bars)` returns a Series or DataFrame (same rows, or rows carrying symbol and event_time). Returns the counts of rows compared and mismatched."""
    bars = bars.sort_values(["symbol", "event_time"]).reset_index(drop=True)
    full = _aligned(feature(bars), bars)
    times = np.sort(bars.event_time.unique())[5:-1]                  # leave a few bars of history before the first cut
    rng = np.random.default_rng(seed)
    picked = rng.choice(times, size=min(cuts, len(times)), replace=False)
    compared = wrong = 0
    first = None
    for cut in picked:
        part = bars[bars.event_time <= cut].reset_index(drop=True)
        got = _aligned(feature(part), part)
        want = full.reindex(got.index)
        for col in got.columns:
            a, b = got[col].to_numpy(), want[col].to_numpy()
            if a.dtype.kind in "fc" or b.dtype.kind in "fc":
                same = np.isclose(a.astype(float), b.astype(float), rtol=rtol, atol=1e-12, equal_nan=True)
            else:
                same = (a == b) | (pd.isna(a) & pd.isna(b))
            compared += len(same)
            bad = ~same
            wrong += int(bad.sum())
            if bad.any() and first is None:
                i = int(np.flatnonzero(bad)[0])
                first = {"column": str(col), "row": [str(x) for x in got.index[i]], "cut": str(pd.Timestamp(cut))}
    return {"cuts": len(picked), "rows_compared": compared, "mismatches": wrong, "first_mismatch": first, "ok": wrong == 0}
