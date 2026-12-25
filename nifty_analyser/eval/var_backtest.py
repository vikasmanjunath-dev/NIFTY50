"""Scores and tests for a one-sided loss quantile (T-225). Returns and quantiles are signed: a breach is r < q."""
from __future__ import annotations

import numpy as np
from scipy.stats import chi2


def pinball(r: np.ndarray, q: np.ndarray, level: float = 0.05) -> float:
    """Mean quantile loss; lower is better, and the true quantile minimises it."""
    d = np.asarray(r, float) - np.asarray(q, float)
    return float(np.mean(np.maximum(level * d, (level - 1) * d)))


def _loglik(k: float, n: float, p: float) -> float:
    return (k * np.log(p) if k else 0.0) + ((n - k) * np.log1p(-p) if n - k else 0.0)


def kupiec(breach: np.ndarray, level: float = 0.05) -> float:
    """p-value that the breach rate equals `level` (assumes independent days)."""
    b = np.asarray(breach, bool)
    n, k = b.size, int(b.sum())
    stat = -2 * (_loglik(k, n, level) - (_loglik(k, n, k / n) if 0 < k < n else 0.0))
    return float(chi2.sf(stat, 1))


def christoffersen(breach: np.ndarray) -> float:
    """p-value that a breach is no more likely the day after a breach."""
    b = np.asarray(breach, int)
    pairs = np.zeros((2, 2))
    for a, c in zip(b[:-1], b[1:]):
        pairs[a, c] += 1
    n0, n1, k0, k1 = pairs[0].sum(), pairs[1].sum(), pairs[0, 1], pairs[1, 1]
    if not n0 or not n1 or not (k0 + k1):
        return 1.0
    p, p0, p1 = (k0 + k1) / (n0 + n1), k0 / n0, k1 / n1
    ll = lambda k, n, q: _loglik(k, n, q) if 0 < q < 1 else 0.0
    stat = -2 * (ll(k0 + k1, n0 + n1, p) - ll(k0, n0, p0) - ll(k1, n1, p1))
    return float(chi2.sf(max(stat, 0.0), 1))


def shortfall_ratio(r: np.ndarray, q: np.ndarray, es: np.ndarray) -> float:
    """Average realised loss over average forecast shortfall on breach days; above 1 means losses were understated."""
    r, q, es = (np.asarray(x, float) for x in (r, q, es))
    hit = r < q
    return float(r[hit].mean() / es[hit].mean()) if hit.any() else float("nan")


def block_interval(by_date: np.ndarray, block: int = 20, draws: int = 2000, seed: int = 0, level: float = 0.95) -> tuple[float, float]:
    """Interval for the mean of a per-date series, resampling runs of consecutive dates so that clustering is kept.
    Runs wrap round from the end to the start, so every date is drawn equally often (B-102)."""
    x = np.asarray(by_date, float)
    n, size = x.size, min(block, x.size)
    rng = np.random.default_rng(seed)
    starts = rng.integers(0, n, (draws, -(-n // size)))
    idx = ((starts[:, :, None] + np.arange(size)) % n).reshape(draws, -1)[:, :n]
    lo, hi = np.quantile(x[idx].mean(axis=1), [(1 - level) / 2, (1 + level) / 2])
    return float(lo), float(hi)


def daily_returns(prices):
    """Log returns from a date-by-name price table. A date on which fewer than half the usual names have a price
    (a stray or placeholder session) is dropped first: left in, it blanks every 250-day window after it (B-103).
    The next return then spans two sessions. Moves of 40% or more are treated as unadjusted breaks."""
    count = prices.notna().sum(axis=1)
    kept = prices[count >= 0.5 * count.rolling(21, center=True, min_periods=1).median()]
    r = np.log(kept).diff()
    return r.where(r.abs() < 0.4)
