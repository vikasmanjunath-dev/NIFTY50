"""T-207: the pattern grid on the research set with fit, confirm and holdout. Procedure fixed in docs/INTRADAY_RULE.md section 10 before any run.

Windows with a purge, a split-day filter, the Holm step-down, and the net-return test of one fixed cell (pattern x bucket x segment, side chosen on fit)."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_pattern_grid import BUCKETS, MIN_N, MIN_STOCKS, _t_p
from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci

FIT = ("2022-01-03", "2024-12-31")
CONFIRM = ("2025-01-02", "2025-11-13")
HOLDOUT = ("2025-11-14", "2026-11-13")
PURGE = 5
GAP = 0.20


def window_days(days, purge: int = PURGE) -> dict[str, set]:
    """Sessions of each window; the last `purge` sessions before each boundary are dropped from the earlier window."""
    d = sorted(set(days))
    out = {}
    for name, (lo, hi) in (("fit", FIT), ("confirm", CONFIRM), ("holdout", HOLDOUT)):
        s = [x for x in d if lo <= x <= hi]
        out[name] = set(s[:-purge] if name != "holdout" and len(s) > purge else s)
    return out


def drop_split_days(bars: pd.DataFrame, gap: float = GAP) -> tuple[pd.DataFrame, dict]:
    """Drop a stock-day, and the day after it, when its overnight gap exceeds `gap` (an unadjusted split or bonus looks like a crash)."""
    b = bars.copy()
    b["day"] = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    first = b.sort_values("event_time").groupby(["symbol", "day"]).agg(o=("open", "first"), c=("close", "last")).reset_index().sort_values(["symbol", "day"])
    first["g"] = (first.o / first.groupby("symbol").c.shift(1) - 1).abs()
    bad = first[first.g > gap]
    nxt = first.assign(bad_prev=first.groupby("symbol").g.shift(1) > gap)
    drop = pd.concat([bad[["symbol", "day"]], nxt[nxt.bad_prev][["symbol", "day"]]]).drop_duplicates()
    key = b.merge(drop.assign(_x=1), on=["symbol", "day"], how="left")["_x"].isna().to_numpy()
    return b[key].drop(columns="day"), {"gap_days": int(len(bad)), "stock_days_dropped": int(len(drop)), "symbols": sorted(bad.symbol.unique().tolist())}


def holm(p, alpha: float = 0.05) -> np.ndarray:
    """Holm step-down: True where the hypothesis is rejected."""
    p = np.asarray(p, float)
    order = np.argsort(p)
    keep = np.zeros(len(p), bool)
    for rank, i in enumerate(order):
        if p[i] <= alpha / (len(p) - rank):
            keep[i] = True
        else:
            break
    return keep


def net_test(prep: pd.DataFrame, flags: pd.DataFrame, cost: pd.Series, cell: dict, days: set, n_boot: int = 1000) -> dict:
    """Net return per signal of one fixed cell on the given sessions: side x return - cost. Needs n >= MIN_N on >= MIN_STOCKS stocks, else eligible = False."""
    lo, hi = next(b for b in BUCKETS if f"{b[0]}-{b[1]}" == cell["bucket"])
    P = prep[prep["usable"] & prep["day"].isin(days)]
    m = (P["bucket"] == BUCKETS.index((lo, hi))) & (P["segment"] == cell["segment"]) & flags.loc[P.index, cell["pattern"]].to_numpy(bool)
    g = P[m]
    n, k = int(len(g)), int(g["symbol"].nunique())
    out = {"n": n, "stocks": k, "eligible": n >= MIN_N and k >= MIN_STOCKS}
    if n == 0:
        return {**out, "net_mean_bps": None, "ci95_bps": None, "p_one_sided": 1.0}
    sg = 1.0 if cell["favoured"] == "long" else -1.0
    net = sg * g["r"].to_numpy() - cost.reindex(g["symbol"]).fillna(float(cost.median())).to_numpy()
    mean, lo_ci, hi_ci = day_block_bootstrap_ci(net, g["dcode"].to_numpy(), n_boot=n_boot)
    two = _t_p(net, g["dcode"].to_numpy())
    p = two / 2 if net.mean() > 0 else 1 - two / 2
    return {**out, "net_mean_bps": float(net.mean() * 1e4), "ci95_bps": [float(lo_ci * 1e4), float(hi_ci * 1e4)], "p_one_sided": float(p)}
