"""Volume clock (T-172, KR8.2): at 10:30, project the full-day volume of a stock and give an 80% interval, using only what is known then.

Known at 10:30: volume of the bars that started before 10:30 today (`cum`), the average full-day volume of the previous `adv_days` sessions (`adv`),
and the typical share of a day's volume traded by 10:30 over the previous `share_days` sessions (`share`). Baseline B ("ADV x static profile", the one KR8.2 names):
full = cum + adv x (1 - share), i.e. today's volume so far plus the usual remainder. Second baseline B2 = cum / share (scale today's volume so far by the usual share), reported beside B. Candidate: log(full) = a + b log(cum) + c log(adv) by least
squares on earlier sessions, interval from the 10th and 90th percentile of its earlier residuals. Every input at day d uses sessions before d only,
and the candidate is refit each quarter on sessions at least `purge` sessions before the quarter starts."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import day_slot

CUT = "10:30"


OPEN_SLOT = "09:15"


def comparable_volume(x: pd.DataFrame) -> pd.DataFrame:
    """`x` (with a `slot` column) with the opening bar's volume set to zero (B-94). The feed reports that volume only for a same-day request and zero for any
    longer one, so a morning fetch and the history it is compared with would otherwise count different things. Prices are untouched."""
    return x.assign(volume=x.volume.where(x.slot != OPEN_SLOT, 0))


def day_table(bars5: pd.DataFrame, adv_days: int = 20, share_days: int = 60, cut: str = CUT) -> pd.DataFrame:
    """One row per (symbol, day): cum, full (actual full-day volume), adv, share (both from earlier sessions), base (baseline projection)."""
    day, slot = day_slot(bars5.event_time)
    x = comparable_volume(bars5.assign(day=day, slot=slot))
    full = x.groupby(["symbol", "day"]).volume.sum().rename("full")
    cum = x[x.slot < cut].groupby(["symbol", "day"]).volume.sum().rename("cum")
    d = pd.concat([full, cum], axis=1).reset_index().sort_values(["symbol", "day"])
    d = d[(d.full > 0) & (d.cum > 0)]
    d["frac"] = d.cum / d.full
    g = d.groupby("symbol")
    d["adv"] = g.full.transform(lambda s: s.shift(1).rolling(adv_days, min_periods=adv_days).mean())
    d["share"] = g.frac.transform(lambda s: s.shift(1).rolling(share_days, min_periods=share_days // 2).median())
    d = d.dropna(subset=["adv", "share"]).copy()
    d["base"] = d.cum + d.adv * (1 - d.share)
    d["base2"] = d.cum / d.share                       # stronger and simpler: scale today's volume so far by the usual share
    return d.reset_index(drop=True)


def _fit(train: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    X = np.column_stack([np.ones(len(train)), np.log(train.cum), np.log(train.adv)])
    y = np.log(train.full)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta, y - X @ beta


def walk_forward(d: pd.DataFrame, start: str, end: str, purge: int = 5, alpha: float = 0.10) -> pd.DataFrame:
    """Predictions for days in [start, end], refit each calendar quarter on sessions at least `purge` sessions before that quarter."""
    days = np.array(sorted(d.day.unique()))
    out = []
    q = pd.to_datetime(d.day).dt.to_period("Q").astype(str)
    for quarter, block in d[(d.day >= start) & (d.day <= end)].groupby(q[(d.day >= start) & (d.day <= end)]):
        first = block.day.min()
        cutoff = days[max(int(np.searchsorted(days, first)) - purge, 0)]
        train = d[d.day < cutoff]
        if len(train) < 500:
            continue
        beta, resid = _fit(train)
        lo_r, hi_r = np.quantile(resid, [alpha, 1 - alpha])
        mu = beta[0] + beta[1] * np.log(block.cum) + beta[2] * np.log(block.adv)
        out.append(block.assign(pred=np.exp(mu), lo=np.exp(mu + lo_r), hi=np.exp(mu + hi_r)))
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def score(p: pd.DataFrame, reps: int = 1000, seed: int = 0) -> dict:
    """Mean absolute percentage error of candidate and baseline, the relative gain, and 80% interval coverage; the gain's 95% interval
    comes from resampling whole days (date-block bootstrap)."""
    ape_c, ape_b = (p.pred - p.full).abs() / p.full, (p.base - p.full).abs() / p.full
    ape_2 = (p.base2 - p.full).abs() / p.full
    days = p.day.to_numpy()
    uniq = np.unique(days)
    idx = {d: np.flatnonzero(days == d) for d in uniq}
    rng = np.random.default_rng(seed)
    gains, gains2 = [], []
    for _ in range(reps):
        pick = np.concatenate([idx[d] for d in rng.choice(uniq, len(uniq))])
        gains.append(1 - ape_c.to_numpy()[pick].mean() / ape_b.to_numpy()[pick].mean())
        gains2.append(1 - ape_c.to_numpy()[pick].mean() / ape_2.to_numpy()[pick].mean())
    lo, hi = np.percentile(gains, [2.5, 97.5])
    lo2, hi2 = np.percentile(gains2, [2.5, 97.5])
    return {"rows": int(len(p)), "days": int(len(uniq)), "stocks": int(p.symbol.nunique()), "mape_candidate": float(ape_c.mean()),
            "mape_baseline": float(ape_b.mean()), "gain": float(1 - ape_c.mean() / ape_b.mean()), "gain_ci95": [float(lo), float(hi)],
            "mape_scaled_baseline": float(ape_2.mean()), "gain_vs_scaled": float(1 - ape_c.mean() / ape_2.mean()), "gain_vs_scaled_ci95": [float(lo2), float(hi2)],
            "coverage80": float(((p.full >= p.lo) & (p.full <= p.hi)).mean())}
