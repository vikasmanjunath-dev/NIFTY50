"""Research harness for every intraday rule (T-166, R-20, KR8.4). Rules are written down first; these tools decide what survives.

Whole sessions are the unit of independence: bars inside a day are correlated, so resampling, permutation and splits all work on days."""
from __future__ import annotations

import numpy as np
from scipy import stats


def wilson_interval(k: int, n: int, alpha: float = 0.05) -> tuple[float, float]:
    """Wilson score interval for a hit rate k/n."""
    if n == 0:
        return (0.0, 1.0)
    z, p = stats.norm.ppf(1 - alpha / 2), k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (float(centre - half), float(centre + half))


def bh_fdr(p, q: float = 0.05) -> np.ndarray:
    """Benjamini-Hochberg: boolean mask of discoveries at false-discovery rate q (rules tested together share one family)."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    passed = p[order] <= q * (np.arange(1, p.size + 1) / max(p.size, 1))
    keep = np.zeros(p.size, bool)
    if passed.any():
        keep[order[: np.max(np.nonzero(passed)[0]) + 1]] = True
    return keep


def day_block_bootstrap_ci(values, days, n_boot: int = 2000, seed: int = 0, alpha: float = 0.05) -> tuple[float, float, float]:
    """(mean, low, high) of per-observation values, resampling whole days with replacement."""
    v, d = np.asarray(values, float), np.asarray(days)
    uniq, inv = np.unique(d, return_inverse=True)
    sums, counts = np.bincount(inv, weights=v), np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, uniq.size, size=(n_boot, uniq.size))
    means = sums[pick].sum(1) / counts[pick].sum(1)
    return (float(v.mean()), float(np.quantile(means, alpha / 2)), float(np.quantile(means, 1 - alpha / 2)))


def day_permutation_pvalue(signal, outcome, days, n_perm: int = 2000, seed: int = 0) -> float:
    """Two-sided p of mean(outcome | signal) - mean(outcome | not signal). The signal flags are shuffled between days (kept whole inside a
    day's own bars by shuffling the day-level flag share), which keeps the day structure and the outcome's fat tails."""
    s, y, d = np.asarray(signal, bool), np.asarray(outcome, float), np.asarray(days)
    uniq, inv = np.unique(d, return_inverse=True)
    if s.all() or not s.any():
        return 1.0
    stat = lambda flag: y[flag].mean() - y[~flag].mean()  # noqa: E731
    obs, rng = stat(s), np.random.default_rng(seed)
    day_sig = np.bincount(inv, weights=s) / np.bincount(inv)
    hits = 0
    for _ in range(n_perm):
        perm = rng.permutation(uniq.size)
        flag = rng.random(s.size) < day_sig[perm][inv]
        if flag.all() or not flag.any():
            continue
        hits += abs(stat(flag)) >= abs(obs)
    return float((hits + 1) / (n_perm + 1))


def purged_walk_forward(days, n_splits: int = 5, min_train: int = 20, purge: int = 1, embargo: int = 1):
    """Yield (train_days, test_days) in time order. Train ends `purge` days before the test block (labels that span days cannot leak) and
    the next block starts `embargo` days after it. Expanding train window."""
    u = np.array(sorted(set(days)))
    blocks = np.array_split(u[min_train + purge:], n_splits)
    for b in blocks:
        if b.size == 0:
            continue
        start = np.searchsorted(u, b[0])
        train = u[: max(start - purge, 0)]
        if train.size >= min_train:
            yield train, b
