"""Per-bar context flags for the pattern grid (T-185). Definitions fixed in docs/INTRADAY_RULE.md section 15 before any run.

`context(bars5)` -> boolean frame on bars5's index: vol_spike, above_vwap, below_vwap, trend_up, trend_down, day_high, day_low.
Every value at a bar uses that bar and earlier bars (and earlier sessions for the volume profile) only. Descriptive context, never a signal (D-013)."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_spike_study import MIN_PRIOR, WINDOW, Z, _cube
from nifty_analyser.features.intraday_trend import trend_state
from nifty_analyser.features.intraday_volume import MAD_SCALE, ZERO_LIMIT
from nifty_analyser.features.intraday_vwap import session_vwap

CONTEXTS = ("vol_spike", "above_vwap", "below_vwap", "trend_up", "trend_down", "day_high", "day_low")
MIN_BAR = 6          # bars into the session before a day high or low counts


def volume_z(bars5: pd.DataFrame) -> pd.Series:
    """Robust volume z of each bar against the stock's slot profile over up to 60 earlier sessions (NaN when the slot is unusable or history is short)."""
    syms, days, c = _cube(bars5)
    V = c["V"]
    Zc = np.full(V.shape, np.nan)
    for d in range(MIN_PRIOR, len(days)):
        wv = V[:, max(0, d - WINDOW):d, :]
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            n = np.isfinite(wv).sum(1)
            med = np.nanmedian(wv, axis=1)
            mad = np.nanmedian(np.abs(wv - med[:, None, :]), axis=1) * MAD_SCALE
            zero = (wv == 0).sum(1) / np.maximum(n, 1)
        Zc[:, d, :] = np.where((n >= MIN_PRIOR) & (zero <= ZERO_LIMIT) & (mad > 0), (V[:, d, :] - med) / mad, np.nan)
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    from nifty_analyser.eval.intraday_range_clock import SLOTS
    si = pd.Index(syms).get_indexer(bars5.symbol)
    di = pd.Index(days).get_indexer(t.dt.strftime("%Y-%m-%d"))
    sl = t.dt.strftime("%H:%M").map({s: i for i, s in enumerate(SLOTS)})
    ok = (si >= 0) & (di >= 0) & sl.notna().to_numpy()
    out = np.full(len(bars5), np.nan)
    out[ok] = Zc[si[ok], di[ok], sl[ok].astype(int).to_numpy()]
    return pd.Series(out, index=bars5.index)


def context(bars5: pd.DataFrame) -> pd.DataFrame:
    b = bars5.sort_values(["symbol", "event_time"])
    day = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    vwap = session_vwap(b)
    key = [b.symbol, day]
    run_hi, run_lo = b.groupby(key).high.cummax(), b.groupby(key).low.cummin()
    nth = b.groupby(key).cumcount()
    st = trend_state(b, 5).state.reindex(b.index)
    out = pd.DataFrame({
        "vol_spike": volume_z(b) >= Z,
        "above_vwap": vwap.notna() & (b.close > vwap),
        "below_vwap": vwap.notna() & (b.close < vwap),
        "trend_up": st == 1, "trend_down": st == -1,
        "day_high": (nth >= MIN_BAR) & (b.high >= run_hi), "day_low": (nth >= MIN_BAR) & (b.low <= run_lo)}, index=b.index)
    return out.reindex(bars5.index).fillna(False).astype(bool)
