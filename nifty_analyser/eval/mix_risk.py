"""Volatility of a basket of names, and how well a forecast of it held up (T-228)."""
from __future__ import annotations

import numpy as np
import pandas as pd


def random_mixes(names: int, mixes: int = 1000, low: int = 5, high: int = 15, seed: int = 0) -> np.ndarray:
    """Equal-weight mixes as a (mixes, names) membership matrix."""
    rng = np.random.default_rng(seed)
    out = np.zeros((mixes, names))
    for row in out:
        row[rng.choice(names, min(int(rng.integers(low, high + 1)), names), replace=False)] = 1
    return out


def correlation(window: np.ndarray, kind: str, sectors: np.ndarray) -> np.ndarray:
    """Correlation of the columns of `window` (rows are days, oldest first, no gaps).
    sample: equal weights. ewma: recent days count more. factor: one market factor, plus what same-sector names share beyond it."""
    x = window - window.mean(axis=0)
    if kind == "ewma":
        x = x * np.sqrt(0.97 ** np.arange(len(x) - 1, -1, -1))[:, None]
    if kind == "factor":
        market = x.mean(axis=1)
        beta = x.T @ market / (market @ market)
        resid = x - np.outer(market, beta)
        cov = np.outer(beta, beta) * (market @ market) + (resid.T @ resid) * (sectors[:, None] == sectors[None, :])
    else:
        cov = x.T @ x
    sd = np.sqrt(np.diag(cov))
    out = cov / np.outer(sd, sd)
    np.fill_diagonal(out, 1.0)
    return out


def sigmas(mixes: np.ndarray, vol: np.ndarray, corr: np.ndarray) -> np.ndarray:
    """Forecast volatility of each mix: equal weights over its members."""
    x = mixes / mixes.sum(axis=1, keepdims=True) * vol
    return np.sqrt(((x @ corr) * x).sum(axis=1))


def past_multiplier(mean_sq_z: pd.Series, horizon: int, min_dates: int = 100) -> pd.Series:
    """Level correction for each date, from dates whose `horizon`-day outcome had ended before it."""
    return np.sqrt(mean_sq_z.expanding(min_periods=min_dates).mean().shift(horizon))
