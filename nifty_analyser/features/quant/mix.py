"""Loss figure for a mix from its forecast volatility (T-270): k times volatility, k fixed by scripts/run_mixvar_study.py."""
from __future__ import annotations

import numpy as np
import pandas as pd


def past_quantile(z_by_date: list[np.ndarray], dates: pd.DatetimeIndex, horizon: int, level: float = 0.05, min_dates: int = 100) -> pd.Series:
    """For each date, minus the `level` quantile of standardised moves from dates whose `horizon`-session outcome had ended."""
    out = []
    for i in range(len(dates)):
        ended = z_by_date[: max(i - horizon + 1, 0)]
        out.append(-float(np.quantile(np.concatenate(ended), level)) if len(ended) >= min_dates else np.nan)
    return pd.Series(out, index=dates)


def loss_figure(sigma_move: float, k: float, amount: float) -> dict:
    """`sigma_move`: forecast volatility of the horizon's log return. Returns the share and rupees passed about 1 time in 20."""
    share = float(-np.expm1(-k * sigma_move))
    return {"loss": share, "rupees": share * amount}
