"""Range clock (T-173, KR8.3): at a cut time (10:30, 11:30, 13:00) give the 10th, 50th and 90th percentile of the remaining high-low range of the day,
as a fraction of the price at the cut, using only what is known then.

Known at the cut: the range so far today (`sofar`), the average of the previous `atr_days` sessions' full-day ranges (`atr`), and an EWMA of the same
(`ewma`, half-life `half_life` sessions). Baselines (both give quantiles as an empirical quantile of remaining / level times today's level, from earlier sessions):
  time-profile x ATR  and  EWMA. Candidate: LightGBM quantile regression on log remaining with features log sofar, log atr, log ewma and log(sofar / atr),
  shifted by a conformal correction (conformalized quantile regression) computed on the latest `calib` share of the training sessions.
Models refit each calendar quarter on sessions at least `purge` sessions before it. Loss: pinball loss at 0.1, 0.5 and 0.9 on the range as a fraction of price."""
from __future__ import annotations

import numpy as np
import pandas as pd
import lightgbm as lgb

from nifty_analyser.data.intraday_bars import IST

QS = (0.1, 0.5, 0.9)
CUTS = ("10:30", "11:30", "13:00")
FEATURES = ["l_sofar", "l_atr", "l_ewma", "l_ratio"]


def day_table(bars5: pd.DataFrame, cut: str, atr_days: int = 20, half_life: float = 5.0) -> pd.DataFrame:
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    x = bars5.assign(day=t.dt.strftime("%Y-%m-%d"), slot=t.dt.strftime("%H:%M"))
    full = x.groupby(["symbol", "day"]).agg(hi=("high", "max"), lo=("low", "min"), cl=("close", "last"))
    full["rng"] = (full.hi - full.lo) / full.cl
    before, after = x[x.slot < cut], x[x.slot >= cut]
    b = before.groupby(["symbol", "day"]).agg(bh=("high", "max"), bl=("low", "min"), px=("close", "last"))
    a = after.groupby(["symbol", "day"]).agg(ah=("high", "max"), al=("low", "min"), n_after=("high", "size"))
    d = full[["rng"]].join(b, how="inner").join(a, how="inner").reset_index().sort_values(["symbol", "day"])
    d["sofar"], d["remaining"] = (d.bh - d.bl) / d.px, (d.ah - d.al) / d.px
    g = d.groupby("symbol").rng
    d["atr"] = g.transform(lambda s: s.shift(1).rolling(atr_days, min_periods=atr_days).mean())
    d["ewma"] = g.transform(lambda s: s.shift(1).ewm(halflife=half_life, min_periods=atr_days).mean())
    d = d[(d.n_after >= 3) & (d.sofar > 0) & (d.remaining > 0)].dropna(subset=["atr", "ewma"]).copy()
    d["l_sofar"], d["l_atr"], d["l_ewma"] = np.log(d.sofar), np.log(d.atr), np.log(d.ewma)
    d["l_ratio"] = d.l_sofar - d.l_atr
    return d[["symbol", "day", "sofar", "remaining", "atr", "ewma"] + FEATURES].reset_index(drop=True)


def pinball(y: np.ndarray, q: np.ndarray, tau: float) -> np.ndarray:
    d = y - q
    return np.maximum(tau * d, (tau - 1) * d)


def _scaled_quantiles(train: pd.DataFrame, block: pd.DataFrame, level: str) -> dict:
    ratio = train.remaining / train[level]
    return {tau: np.quantile(ratio, tau) * block[level].to_numpy() for tau in QS}


def _candidate(train: pd.DataFrame, block: pd.DataFrame, calib: float) -> dict:
    days = np.array(sorted(train.day.unique()))
    split = days[int(len(days) * (1 - calib))]
    fit, cal = train[train.day < split], train[train.day >= split]
    y_fit, y_cal = np.log(fit.remaining), np.log(cal.remaining)
    models = {tau: lgb.LGBMRegressor(objective="quantile", alpha=tau, n_estimators=150, learning_rate=0.05, num_leaves=15, min_child_samples=50,
                                      subsample=0.8, subsample_freq=1, colsample_bytree=0.9, random_state=0, verbose=-1).fit(fit[FEATURES], y_fit) for tau in QS}
    pred = {tau: m.predict(block[FEATURES]) for tau, m in models.items()}
    lo_c, hi_c = models[0.1].predict(cal[FEATURES]), models[0.9].predict(cal[FEATURES])
    score = np.maximum(lo_c - y_cal, y_cal - hi_c)                    # conformity: how far outside the 10-90 band the calibration days fell
    adj = float(np.quantile(score, min(1.0, (1 - 0.2) * (1 + 1 / len(score)))))
    pred[0.1], pred[0.9] = pred[0.1] - adj, pred[0.9] + adj
    pred[0.5] = np.clip(pred[0.5], pred[0.1], pred[0.9])
    return {tau: np.exp(v) for tau, v in pred.items()}


def walk_forward(d: pd.DataFrame, start: str, end: str, purge: int = 5, calib: float = 0.2, min_train: int = 2000) -> pd.DataFrame:
    days = np.array(sorted(d.day.unique()))
    sel = d[(d.day >= start) & (d.day <= end)]
    out = []
    for quarter, block in sel.groupby(pd.to_datetime(sel.day).dt.to_period("Q").astype(str)):
        cutoff = days[max(int(np.searchsorted(days, block.day.min())) - purge, 0)]
        train = d[d.day < cutoff]
        if len(train) < min_train:
            continue
        block = block.copy()
        for name, level in (("atr", "atr"), ("ewma", "ewma")):
            for tau, v in _scaled_quantiles(train, block, level).items():
                block[f"{name}_{tau}"] = v
        for tau, v in _candidate(train, block, calib).items():
            block[f"cand_{tau}"] = v
        out.append(block)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def _loss(p: pd.DataFrame, prefix: str) -> np.ndarray:
    return np.mean([pinball(p.remaining.to_numpy(), p[f"{prefix}_{tau}"].to_numpy(), tau) for tau in QS], axis=0)


def score(p: pd.DataFrame, reps: int = 1000, seed: int = 0) -> dict:
    """Mean pinball loss of candidate, time-profile x ATR and EWMA; gain over the better baseline with a date-block bootstrap interval; 80% band coverage."""
    lc, la, le = _loss(p, "cand"), _loss(p, "atr"), _loss(p, "ewma")
    best = la if la.mean() <= le.mean() else le
    days = p.day.to_numpy()
    uniq = np.unique(days)
    idx = {d: np.flatnonzero(days == d) for d in uniq}
    rng = np.random.default_rng(seed)
    gains = []
    for _ in range(reps):
        pick = np.concatenate([idx[d] for d in rng.choice(uniq, len(uniq))])
        gains.append(1 - lc[pick].mean() / best[pick].mean())
    lo, hi = np.percentile(gains, [2.5, 97.5])
    return {"rows": int(len(p)), "days": int(len(uniq)), "stocks": int(p.symbol.nunique()), "pinball_candidate": float(lc.mean()), "pinball_atr": float(la.mean()),
            "pinball_ewma": float(le.mean()), "best_baseline": "atr" if best is la else "ewma", "gain": float(1 - lc.mean() / best.mean()),
            "gain_ci95": [float(lo), float(hi)], "coverage80": float(((p.remaining >= p["cand_0.1"]) & (p.remaining <= p["cand_0.9"])).mean())}
