"""Price and activity facts for one stock from its daily bars (T-223). A value is None below its minimum history."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.features.quant.registry import BY_KEY

YEAR = 252


def _annual_vol(returns: pd.Series, days: int) -> float:
    return float(returns.tail(days).std() * np.sqrt(YEAR))


def _rank_of_latest(series: pd.Series) -> float:
    """Share of the values below the last one, both computed the same way, so the last is never below itself."""
    return float((series < series.iloc[-1]).mean()) if len(series) else float("nan")


def stock_facts(bars: pd.DataFrame) -> dict:
    """`bars`: one instrument's rows with event_time, close, volume; rows without a close are ignored.
    Each entry is {value, n, as_of} plus `date` where the value is a past event."""
    f = bars[bars.close.notna()].sort_values("event_time")
    if f.empty:
        return {}
    close, volume = f.close.astype(float).reset_index(drop=True), f.volume.astype(float).reset_index(drop=True)
    day = f.event_time.dt.strftime("%Y-%m-%d").reset_index(drop=True)
    ret = np.log(close).diff()
    n, last, year = len(close), float(close.iloc[-1]), close.tail(YEAR)
    values: dict[str, tuple] = {
        "vol_20d": (lambda: _annual_vol(ret, 20), None),
        "vol_66d": (lambda: _annual_vol(ret, 66), None),
        "vol_percentile": (lambda: _rank_of_latest(ret.rolling(20).std().tail(5 * YEAR).dropna()), None),
        "drawdown": (lambda: last / float(year.max()) - 1, None),
        "max_drawdown": (lambda: float((year / year.cummax() - 1).min()), None),
        "worst_day": (lambda: float(np.expm1(ret.min())), lambda: day[int(ret.idxmin())]),
        "worst_20d": (lambda: float(np.expm1(ret.rolling(20).sum().min())), lambda: day[int(ret.rolling(20).sum().idxmin())]),
        **{f"return_{k}": ((lambda d=d: last / float(close.iloc[-d - 1]) - 1), None) for k, d in (("1m", 21), ("3m", 63), ("6m", 126), ("12m", 252))},
        "from_high": (lambda: last / float(year.max()) - 1, None),
        "from_low": (lambda: last / float(year.min()) - 1, None),
        "vs_50d": (lambda: last / float(close.tail(50).mean()) - 1, None),
        "vs_200d": (lambda: last / float(close.tail(200).mean()) - 1, None),
        "traded_value": (lambda: float((close * volume).tail(20).median()), None),
        "relative_volume": (lambda: float(volume.tail(20).median() / volume.tail(YEAR).median()), None),
    }
    out = {}
    for key, (value, when) in values.items():
        enough = n >= BY_KEY[key].min_n
        v = value() if enough else None
        entry = {"value": v if v is not None and np.isfinite(v) else None, "n": n, "as_of": day.iloc[-1]}
        if enough and when:
            entry["date"] = when()
        out[key] = entry
    return out
