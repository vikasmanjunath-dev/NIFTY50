"""Trade journal, step 2 (T-192): what the paired round trips say about the trader, with intervals. Descriptive, local only (R-18).

Buckets follow the pre-registered time buckets (docs/INTRADAY_RULE.md section 2). Every table carries n and a day-block bootstrap interval on mean net
P&L, so a handful of trades never reads as a pattern. Over-trading flags are counts, not advice."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci

BUCKETS = [("09:15-10:00", "09:15", "10:00"), ("10:00-11:30", "10:00", "11:30"), ("11:30-13:30", "11:30", "13:30"),
           ("13:30-15:00", "13:30", "15:00"), ("15:00-15:30", "15:00", "15:30")]
MIN_TRADES = 30       # below this the interval is shown but marked thin


def bucket_of(ts) -> str:
    if pd.isna(ts):
        return "unknown"
    hm = pd.Timestamp(ts).strftime("%H:%M")
    return next((n for n, a, b in BUCKETS if a <= hm < b), "outside")


def by_bucket(trips: pd.DataFrame) -> pd.DataFrame:
    """Per entry-time bucket: n, mean net, interval (low, high), win share, charges share of gross profit, median hold minutes, thin flag."""
    t = trips.assign(bucket=trips.entry_time.map(bucket_of))
    rows = []
    for name, g in t.groupby("bucket", sort=True):
        mean, lo, hi = day_block_bootstrap_ci(g.net.to_numpy(), g.day.to_numpy(), n_boot=1000) if len(g) else (float("nan"),) * 3
        gross_pos = g.gross.clip(lower=0).sum()
        rows.append(dict(bucket=name, n=len(g), mean_net=round(mean, 2), low=round(lo, 2), high=round(hi, 2), win_share=round(float((g.net > 0).mean()), 3),
                         charges_share=round(float(g.charges.sum() / gross_pos), 3) if gross_pos > 0 else None,
                         median_hold_min=g.hold_min.median(), thin=len(g) < MIN_TRADES))
    return pd.DataFrame(rows)


def overtrading(trips: pd.DataFrame, per_day_limit: int = 20, reentry_min: float = 15.0) -> dict:
    """Counts of days above `per_day_limit` round trips and of re-entries in the same stock within `reentry_min` minutes of a losing exit."""
    per_day = trips.groupby("day").size()
    t = trips.sort_values(["symbol", "day", "entry_time"])
    prev_exit, prev_net = t.groupby(["symbol", "day"]).exit_time.shift(), t.groupby(["symbol", "day"]).net.shift()
    gap = (t.entry_time - prev_exit).dt.total_seconds() / 60
    quick = (prev_net < 0) & (gap >= 0) & (gap <= reentry_min)
    return {"days_over_limit": int((per_day > per_day_limit).sum()), "days": int(per_day.size), "quick_reentries_after_loss": int(quick.sum()), "trades": int(len(t))}


def summary(trips: pd.DataFrame) -> dict:
    n = len(trips)
    if n == 0:
        return {"n": 0}
    mean, lo, hi = day_block_bootstrap_ci(trips.net.to_numpy(), trips.day.to_numpy(), n_boot=1000)
    return {"n": n, "net": round(float(trips.net.sum()), 2), "gross": round(float(trips.gross.sum()), 2), "charges": round(float(trips.charges.sum()), 2),
            "mean_net": round(mean, 2), "low": round(lo, 2), "high": round(hi, 2), "thin": n < MIN_TRADES}
