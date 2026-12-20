"""Pattern evidence grid (T-184) and direction gate (T-187). Procedure fixed in docs/INTRADAY_RULE.md section 9 before any run.

One cell = pattern x timeframe x time bucket x segment. Outcome: return from the signal bar's close to the close of the bar that starts three bars
later, same session. Excess = flagged return minus the mean of all bars in the same timeframe, bucket, segment and volatility tercile. Descriptive
context: a pass records evidence, never a signal (D-013). On a store under 12 months no cell can be E3, so the best class here is E2.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from nifty_analyser.data import intraday_quality as q
from nifty_analyser.data.intraday_bars import CLOSING, IST
from nifty_analyser.eval.intraday_stats import bh_fdr, day_block_bootstrap_ci, day_permutation_pvalue

BUCKETS = (("09:15", "10:00"), ("10:00", "11:30"), ("11:30", "13:30"), ("13:30", "15:00"), ("15:00", "15:30"))
SEGMENTS = ("nifty50", "midcap150", "other")
HORIZON, ATR_BARS = 3, 20
MIN_N, MIN_STOCKS, SCREEN = 100, 30, 0.01
BULL = ("hammer", "dragonfly_doji", "bull_marubozu", "bull_engulfing", "bull_harami", "piercing", "morning_star", "three_soldiers")
BEAR = ("shooting_star", "bear_marubozu", "bear_engulfing", "bear_harami", "dark_cloud", "evening_star", "three_crows")


def clean(bars: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Drop bad OHLC, duplicate and frozen-run rows (data/intraday_quality, section 7 of the rule) and count them."""
    b = bars.reset_index(drop=True)
    bad, dup, fro = q.bad_ohlc(b).index, b.index[b.duplicated(["symbol", "event_time"], keep="first")], q.frozen(b).index
    drop = bad.union(dup).union(fro)
    return b.drop(index=drop), {"bad_ohlc": len(bad), "duplicates": len(dup), "frozen": len(fro), "kept": len(b) - len(drop)}


def prepare(bars: pd.DataFrame, minutes: int, segment: dict, horizon: int = HORIZON) -> pd.DataFrame:
    """Completed, cleaned bars of one interval -> one row per bar (same index labels): day, slot, bucket, segment, volatility tercile,
    gross return `r` (NaN when the exit bar is missing or either bar is in the closing slots) and `usable`."""
    b = bars.sort_values(["symbol", "event_time"])
    et = pd.to_datetime(b["event_time"]).dt.tz_convert(IST)
    step = pd.Timedelta(minutes=horizon * minutes)
    slot, exit_slot = et.dt.strftime("%H:%M"), (et + step).dt.strftime("%H:%M")
    day = et.dt.strftime("%Y-%m-%d")
    atr = (b["high"] - b["low"]).groupby(b["symbol"], sort=False).transform(lambda s: s.shift(1).rolling(ATR_BARS, min_periods=ATR_BARS).mean())
    exit_close = b.set_index(["symbol", "event_time"])["close"].reindex(pd.MultiIndex.from_arrays([b["symbol"], b["event_time"] + step])).to_numpy()
    ok = ~slot.isin(CLOSING) & ~exit_slot.isin(CLOSING)
    out = pd.DataFrame({"symbol": b["symbol"], "day": day, "dcode": pd.factorize(day)[0], "slot": slot, "atr_frac": atr / b["close"],
                        "r": np.where(ok, exit_close / b["close"].to_numpy() - 1, np.nan)}, index=b.index)
    out["bucket"] = -1
    for i, (lo, hi) in enumerate(BUCKETS):
        out.loc[(slot >= lo) & (slot < hi), "bucket"] = i
    out["segment"] = b["symbol"].map(segment).fillna("other")
    out["tercile"] = pd.qcut(out["atr_frac"], 3, labels=False, duplicates="drop")
    out["usable"] = out["r"].notna() & out["atr_frac"].notna() & (out["bucket"] >= 0) & ~slot.isin(CLOSING)
    return out


def cost_fractions(bars5: pd.DataFrame, daily: pd.DataFrame, order: float = 1e5, coef: float = 0.5) -> pd.Series:
    """Round-trip cost as a fraction of the order, one constant per stock: statutory charges + Corwin-Schultz spread (mean of per-session
    estimates) + 2 x impact. `daily` needs symbol, event_time, ret, turnover_lacs; the last 20 sessions give volatility and traded value."""
    from nifty_analyser.features import intraday_costs as ic
    base = ic.charges(order, order)["total"] / order
    day = pd.to_datetime(bars5["event_time"]).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    spread = {}
    for (sym, _), g in bars5.groupby([bars5["symbol"], day], sort=False):
        if len(g) >= 10:
            spread.setdefault(sym, []).append(ic.corwin_schultz(g["high"].to_numpy(), g["low"].to_numpy()))
    spread = pd.Series({s: float(np.mean(v)) for s, v in spread.items()})
    last = daily.sort_values("event_time").groupby("symbol").tail(20).groupby("symbol")
    sigma, adv = last["ret"].std(), last["turnover_lacs"].median() * 1e5
    imp = pd.Series({s: ic.impact_bps(sigma[s], order, adv[s], coef) / 1e4 for s in sigma.index if adv[s] > 0 and np.isfinite(sigma[s])})
    cost = base + spread.reindex(sigma.index.union(spread.index)).fillna(spread.median()) + 2 * imp.reindex(sigma.index.union(spread.index)).fillna(imp.median())
    return cost


def _t_p(excess: np.ndarray, days: np.ndarray) -> float:
    """Two-sided p of mean(excess) = 0 with errors clustered by session (t with sessions - 1 degrees of freedom)."""
    u, inv = np.unique(days, return_inverse=True)
    if u.size < 2:
        return 1.0
    n_d, s_d = np.bincount(inv).astype(float), np.bincount(inv, weights=excess)
    mu = s_d.sum() / n_d.sum()
    se = np.sqrt(u.size / (u.size - 1) * np.sum((s_d - mu * n_d) ** 2)) / n_d.sum()
    return 1.0 if se == 0 else float(2 * stats.t.sf(abs(mu / se), u.size - 1))


def grid(prep: pd.DataFrame, flags: pd.DataFrame, cost: pd.Series, timeframe: str, n_perm: int = 2000, n_boot: int = 1000, log=None, fdr: bool = True) -> tuple[list[dict], dict]:
    """flags: boolean frame on prep's index, one column per pattern. -> (every cell, meta). Section 9 of the rule."""
    P = prep[prep["usable"]]
    F = flags.loc[P.index].to_numpy(bool)
    fill = float(cost.median())
    cells, eligible = [], []
    for bi, (lo, hi) in enumerate(BUCKETS):
        for seg in SEGMENTS:
            m = ((P["bucket"] == bi) & (P["segment"] == seg)).to_numpy()
            g, Fg = P[m], F[m]
            rd = (g["r"] - g.groupby("tercile")["r"].transform("mean")).to_numpy() if len(g) else np.array([])
            y, d, sym = g["r"].to_numpy(), g["dcode"].to_numpy(), g["symbol"].to_numpy()
            sc = pd.factorize(g["symbol"])[0].astype(np.int64)
            cs = cost.reindex(sym).fillna(fill).to_numpy() if len(g) else np.array([])
            if log:
                log(f"{timeframe} bucket {lo}-{hi} {seg}: {len(g)} bars, eligible so far {len(eligible)}")
            stock_days = np.unique(sc * (int(d.max()) + 1 if len(d) else 1) + d).size if len(g) else 0
            for j, name in enumerate(flags.columns):
                f = Fg[:, j] if len(g) else np.zeros(0, bool)
                n, k = int(f.sum()), int(np.unique(sc[f]).size) if f.any() else 0
                cell = {"timeframe": timeframe, "pattern": name, "bucket": f"{lo}-{hi}", "segment": seg, "n": n, "stocks": k, "class": "E0"}
                cells.append(cell)
                if n < MIN_N or k < MIN_STOCKS:
                    continue
                excess = float(rd[f].mean())
                p1 = _t_p(rd[f], d[f])
                p = day_permutation_pvalue(f, rd, d, n_perm=n_perm) if p1 < SCREEN else 1.0
                c = cs[f]
                net = {side: day_block_bootstrap_ci(sg * y[f] - c, d[f], n_boot=n_boot) for side, sg in (("long", 1.0), ("short", -1.0))}
                favoured = "long" if excess > 0 else "short"
                cell.update({"share_of_stock_days": round(np.unique(sc[f] * (int(d.max()) + 1) + d[f]).size / stock_days, 4), "gross_mean_bps": float(y[f].mean() * 1e4),
                             "excess_bps": excess * 1e4, "p_screen": p1, "p": p, "favoured": favoured,
                             "net_long_bps": [x * 1e4 for x in net["long"]], "net_short_bps": [x * 1e4 for x in net["short"]],
                             "net_favoured_interval_above_zero": bool(net[favoured][1] > 0)})
                eligible.append(cell)
    keep = bh_fdr([c["p"] for c in eligible], 0.05) if eligible and fdr else []
    for c, kp in zip(eligible, keep if fdr else [False] * len(eligible)):
        c["class"] = "E2" if kp else "E1"
    return cells, {"cells": len(cells), "eligible": len(eligible), "screened": sum(c["p_screen"] < SCREEN for c in eligible), "discoveries": int(np.sum(keep)) if eligible else 0}


def pattern_direction(flags: pd.DataFrame) -> pd.Series:
    """+1 when a bullish pattern is flagged and no bearish one, -1 for the reverse, else 0 (neutral patterns carry no direction)."""
    bull, bear = flags[list(BULL)].any(axis=1), flags[list(BEAR)].any(axis=1)
    return pd.Series(np.where(bull & ~bear, 1, np.where(bear & ~bull, -1, 0)), index=flags.index)


def auc_ci(direction, up, down, days, n_boot: int = 2000, seed: int = 0) -> dict:
    """AUC of a +1/-1 direction against two exclusive outcomes: 0.5 x (P(+1 | up) + P(-1 | down)), with a day-block bootstrap
    interval and a two-sided bootstrap p against 0.5."""
    d, up, down = np.asarray(direction), np.asarray(up, bool), np.asarray(down, bool)
    u, inv = np.unique(days, return_inverse=True)
    f = lambda m: np.bincount(inv, weights=m.astype(float), minlength=u.size)  # noqa: E731
    A, U, B, W = f((d > 0) & up), f(up), f((d < 0) & down), f(down)
    if U.sum() == 0 or W.sum() == 0:
        return {"auc": float("nan"), "ci95": [float("nan")] * 2, "p": 1.0}
    pick = np.random.default_rng(seed).integers(0, u.size, size=(n_boot, u.size))
    boots = 0.5 * (A[pick].sum(1) / np.maximum(U[pick].sum(1), 1) + B[pick].sum(1) / np.maximum(W[pick].sum(1), 1))
    p = 2 * min(np.mean(boots <= 0.5), np.mean(boots >= 0.5))
    return {"auc": float(0.5 * (A.sum() / U.sum() + B.sum() / W.sum())), "ci95": [float(np.quantile(boots, .025)), float(np.quantile(boots, .975))],
            "p": float(min(1.0, max(p, 1 / (n_boot + 1))))}


def direction_test(name: str, direction, r, cost, days, symbols, n_boot: int = 2000) -> dict:
    """One gate test on bars where `direction` is +1 or -1 and the return exists. Gross AUC uses the sign of the return; net AUC uses
    the net-decisive sign (long wins net if r > cost, short if r < -cost; other bars dropped)."""
    d, r, c, days, sym = (np.asarray(x) for x in (direction, r, cost, days, symbols))
    m = (d != 0) & np.isfinite(r)
    d, r, c, days, sym = d[m], r[m], c[m], days[m], sym[m]
    out = {"test": name, "n": int(m.sum()), "stocks": int(pd.Series(sym).nunique()), "class": "E0"}
    if out["n"] < MIN_N or out["stocks"] < MIN_STOCKS:
        return out
    g = auc_ci(d, r > 0, r < 0, days, n_boot)
    nt = auc_ci(d, r > c, r < -c, days, n_boot)
    win = (d * r - c > 0).astype(float)
    out.update({"auc_gross": g["auc"], "auc_gross_ci95": g["ci95"], "p": g["p"], "auc_net": nt["auc"], "auc_net_ci95": nt["ci95"],
                "net_win_rate": list(day_block_bootstrap_ci(win, days, n_boot=1000)), "share_long": float((d > 0).mean())})
    return out


def gate(tests: list[dict]) -> list[dict]:
    """BH-FDR 5% over the eligible tests' gross-AUC p; E2 when significant and the interval excludes 0.5. Nothing renders (E3 unreachable here)."""
    ok = [t for t in tests if "p" in t]
    keep = bh_fdr([t["p"] for t in ok], 0.05) if ok else []
    for t, kp in zip(ok, keep):
        sig = bool(kp) and not (t["auc_gross_ci95"][0] <= 0.5 <= t["auc_gross_ci95"][1])
        t["class"], t["net_auc_ci_above_half"] = ("E2" if sig else "E1"), bool(t["auc_net_ci95"][0] > 0.5)
        t["wrong_way"] = bool(sig and t["auc_gross"] < 0.5)   # significant, but the signalled direction is the losing one
    for t in tests:
        t["rendered"] = False
    return tests
