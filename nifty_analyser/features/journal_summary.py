"""Trade journal, step 2 (T-192): what the paired round trips say about the trader, with intervals. Descriptive, local only (R-18).

Buckets follow the pre-registered time buckets (docs/INTRADAY_RULE.md section 2). Every table carries n and a day-block bootstrap interval on mean net
P&L, so a handful of trades never reads as a pattern. With trades from fewer than two days there is no interval (low and high are None): resampling
one day only repeats it, which would look like certainty. A figure that cannot be computed is None, never NaN. Break-even trades are not wins.
Over-trading flags are counts, not advice."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci

BUCKETS = [("09:15-10:00", "09:15", "10:00"), ("10:00-11:30", "10:00", "11:30"), ("11:30-13:30", "11:30", "13:30"),
           ("13:30-15:00", "13:30", "15:00"), ("15:00-15:30", "15:00", "15:30")]
MIN_TRADES = 30       # below this the interval is shown but marked thin
MIN_DAYS = 5          # likewise for the number of trading days, the unit the bootstrap resamples


def bucket_of(ts) -> str:
    if pd.isna(ts):
        return "unknown"
    hm = pd.Timestamp(ts).strftime("%H:%M")
    return next((n for n, a, b in BUCKETS if a <= hm < b), "outside")


def _interval(g: pd.DataFrame) -> tuple[float, float | None, float | None, bool]:
    """(mean net, low, high, thin) of a non-empty group of trips."""
    mean, days = float(g.net.mean()), g.day.nunique()
    thin = bool(len(g) < MIN_TRADES or days < MIN_DAYS)
    if days < 2:
        return round(mean, 2), None, None, thin
    _, lo, hi = day_block_bootstrap_ci(g.net.to_numpy(), g.day.to_numpy(), n_boot=1000)
    return round(mean, 2), round(lo, 2), round(hi, 2), thin


def by_bucket(trips: pd.DataFrame) -> pd.DataFrame:
    """Per entry-time bucket: n, mean net, interval (low, high), win share, charges share of gross profit, median hold minutes, thin flag."""
    if len(trips) == 0:
        return pd.DataFrame(columns=["bucket", "n", "days", "mean_net", "low", "high", "win_share", "charges_share", "median_hold_min", "thin"])
    t = trips.assign(bucket=trips.entry_time.map(bucket_of))
    rows = []
    for name, g in t.groupby("bucket", sort=True):
        mean, lo, hi, thin = _interval(g)
        gross_pos, hold = g.gross.clip(lower=0).sum(), g.hold_min.median()
        rows.append(dict(bucket=name, n=len(g), days=int(g.day.nunique()), mean_net=mean, low=lo, high=hi, win_share=round(float((g.net > 0).mean()), 3),
                         charges_share=round(float(g.charges.sum() / gross_pos), 3) if gross_pos > 0 else None,
                         median_hold_min=None if pd.isna(hold) else float(hold), thin=thin))
    return pd.DataFrame(rows).astype({"low": object, "high": object, "median_hold_min": object, "charges_share": object})


def overtrading(trips: pd.DataFrame, per_day_limit: int = 20, reentry_min: float = 15.0) -> dict:
    """Counts of days above `per_day_limit` round trips and of re-entries in the same stock within `reentry_min` minutes of a losing exit."""
    if len(trips) == 0:
        return {"days_over_limit": 0, "days": 0, "quick_reentries_after_loss": 0, "trades": 0, "untimed_trades": 0}
    per_day = trips.groupby("day").size()
    t = trips.sort_values(["symbol", "day", "entry_time"])
    prev_exit, prev_net = t.groupby(["symbol", "day"]).exit_time.shift(), t.groupby(["symbol", "day"]).net.shift()
    gap = (pd.to_datetime(t.entry_time) - pd.to_datetime(prev_exit)).dt.total_seconds() / 60
    quick = (prev_net < 0) & (gap >= 0) & (gap <= reentry_min)
    return {"days_over_limit": int((per_day > per_day_limit).sum()), "days": int(per_day.size), "quick_reentries_after_loss": int(quick.sum()), "trades": int(len(t)),
            "untimed_trades": int(pd.to_datetime(t.entry_time).isna().sum())}


def summary(trips: pd.DataFrame) -> dict:
    n = len(trips)
    if n == 0:
        return {"n": 0}
    mean, lo, hi, thin = _interval(trips)
    return {"n": n, "days": int(trips.day.nunique()), "net": round(float(trips.net.sum()), 2), "gross": round(float(trips.gross.sum()), 2),
            "charges": round(float(trips.charges.sum()), 2), "mean_net": mean, "low": lo, "high": hi, "thin": thin}
