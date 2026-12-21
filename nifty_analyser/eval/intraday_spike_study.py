"""Volume spike and absorption versus next-bar range expansion (T-177). Procedure fixed in docs/INTRADAY_RULE.md section 14 before the first run.
Descriptive range context, never a signal (D-013). Nothing is adopted on one window."""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_pattern_grid import BUCKETS, SEGMENTS, SCREEN, _t_p
from nifty_analyser.eval.intraday_range_clock import SLOTS
from nifty_analyser.eval.intraday_stats import bh_fdr, day_block_bootstrap_ci, day_permutation_pvalue
from nifty_analyser.features.intraday_volume import MAD_SCALE, ZERO_LIMIT

Z, MIN_PRIOR, WINDOW, MIN_N, MIN_STOCKS = 3.0, 20, 60, 100, 30
LAST_BODY = SLOTS.index("15:10")
GROUPS = ("spike", "absorption", "wide_spike")


def _cube(bars5: pd.DataFrame):
    t = pd.to_datetime(bars5.event_time).dt.tz_convert(IST)
    day, slot = t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M").map({s: i for i, s in enumerate(SLOTS)})
    ok = slot.notna().to_numpy()
    b = bars5[ok].assign(day=day[ok].to_numpy(), slot=slot[ok].astype(int).to_numpy()).drop_duplicates(["symbol", "day", "slot"])
    syms, days = sorted(b.symbol.unique()), sorted(b.day.unique())
    si, di = pd.Index(syms).get_indexer(b.symbol), pd.Index(days).get_indexer(b.day)
    cube = {}
    for name, col in (("V", b.volume), ("R", b.high - b.low)):
        a = np.full((len(syms), len(days), len(SLOTS)), np.nan)
        a[si, di, b.slot.to_numpy()] = col.to_numpy()
        cube[name] = a
    return syms, days, cube


def spike_table(bars5: pd.DataFrame, segment: dict, min_prior: int = MIN_PRIOR, window: int = WINDOW, z: float = Z) -> pd.DataFrame:
    """One row per bar whose next bar is a body bar of the same session and whose slot is usable: flags and outcomes. Profiles use earlier sessions only."""
    syms, days, c = _cube(bars5)
    V, R = c["V"], c["R"]
    out = []
    slots = np.arange(1, LAST_BODY)                                     # bar slots 09:20 to 15:05: the next bar is a body bar
    for d in range(min_prior, len(days)):
        lo = max(0, d - window)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            wv, wr = V[:, lo:d, :], R[:, lo:d, :]
            n = np.isfinite(wv).sum(1)
            med = np.nanmedian(wv, axis=1)
            mad = np.nanmedian(np.abs(wv - med[:, None, :]), axis=1) * MAD_SCALE
            zero = (wv == 0).sum(1) / np.maximum(n, 1)
            mr = np.nanmedian(wr, axis=1)
        usable = (n >= min_prior) & (zero <= ZERO_LIMIT) & (mad > 0)
        v, r = V[:, d, :], R[:, d, :]
        zz = np.where(usable, (v - med) / mad, np.nan)
        i = slots[None, :]
        rng, nxt, mr_i, mr_n = r[:, 1:LAST_BODY], r[:, 2:LAST_BODY + 1], mr[:, 1:LAST_BODY], mr[:, 2:LAST_BODY + 1]
        ok = np.isfinite(zz[:, 1:LAST_BODY]) & np.isfinite(rng) & np.isfinite(nxt) & (nxt > 0) & (mr_n > 0) & (mr_i > 0)
        spike = np.where(ok, zz[:, 1:LAST_BODY] >= z, False)
        absorb = spike & (rng <= mr_i)
        y3 = np.full(rng.shape, np.nan)
        s3, m3 = np.full(rng.shape, np.nan), np.full(rng.shape, np.nan)
        for k in range(len(slots)):
            if slots[k] + 3 <= LAST_BODY:
                a, b = r[:, slots[k] + 1:slots[k] + 4], mr[:, slots[k] + 1:slots[k] + 4]
                s3[:, k], m3[:, k] = a.sum(1), b.sum(1)                  # NaN if any of the three is missing
        y3 = np.where((s3 > 0) & (m3 > 0), np.log(s3 / m3), np.nan)
        si, ki = np.nonzero(ok)
        out.append(pd.DataFrame({"symbol": np.array(syms)[si], "d": d, "slot": slots[ki], "y": np.log(nxt[si, ki] / mr_n[si, ki]), "y3": y3[si, ki],
                                 "ratio": np.where(rng[si, ki] > 0, nxt[si, ki] / rng[si, ki], np.nan),
                                 "own": np.where(rng[si, ki] > 0, np.log(np.where(rng[si, ki] > 0, rng[si, ki], 1.0) / mr_i[si, ki]), np.nan), "spike": spike[si, ki], "absorption": absorb[si, ki]}))
    if not out:                                                          # fewer sessions than min_prior + 1: nothing to flag yet
        return pd.DataFrame(columns=["symbol", "d", "slot", "y", "y3", "ratio", "own", "spike", "absorption", "wide_spike", "segment", "bucket", "base", "excess"])
    t = pd.concat(out, ignore_index=True)
    t["wide_spike"] = t.spike & ~t.absorption
    t["segment"] = t.symbol.map(segment).fillna("other")
    st = np.array([SLOTS[k] for k in t.slot])
    t["bucket"] = -1
    for bi, (lo_, hi_) in enumerate(BUCKETS):
        t.loc[(st >= lo_) & (st < hi_), "bucket"] = bi
    base = t[~t.spike].groupby(["slot", "segment"]).y.mean().rename("base")
    t = t.join(base, on=["slot", "segment"])
    t["excess"] = t.y - t.base
    return t[(t.bucket >= 0) & t.excess.notna()].reset_index(drop=True)


def _row(t: pd.DataFrame, f: np.ndarray, label: dict, n_perm: int, n_boot: int) -> dict:
    n, k = int(f.sum()), int(t.symbol[f].nunique())
    cell = {**label, "n": n, "stocks": k, "class": "E0"}
    if n < MIN_N or k < MIN_STOCKS:
        return cell
    ex, d = t.excess.to_numpy(), t.d.to_numpy()
    m, lo, hi = day_block_bootstrap_ci(ex[f], d[f], n_boot=n_boot)
    p1 = _t_p(ex[f], d[f])
    cell.update({"mean_excess_log": m, "ci95": [lo, hi], "p_screen": p1, "p": (day_permutation_pvalue(f, ex, d, n_perm=n_perm) if p1 < SCREEN else 1.0) if n_perm else None,
                 "share_next_wider_than_slot_median": float((t.y.to_numpy()[f] > 0).mean())})
    return cell


def grid(t: pd.DataFrame, n_perm: int = 2000, n_boot: int = 1000) -> tuple[list[dict], dict]:
    cells = []
    for g in GROUPS:
        for bi, (lo, hi) in enumerate(BUCKETS):
            for seg in SEGMENTS:
                m = ((t.bucket == bi) & (t.segment == seg)).to_numpy()
                sub = t[m]
                cells.append(_row(sub, sub[g].to_numpy(bool), {"group": g, "bucket": f"{lo}-{hi}", "segment": seg}, n_perm, n_boot))
    el = [c for c in cells if "p" in c]
    keep = bh_fdr([c["p"] for c in el], 0.05) if el else []
    for c, k in zip(el, keep):
        c["class"] = "E2" if k else "E1"
    pooled, y3x = [], t.y3 - t.groupby(["slot", "segment"]).y3.transform("mean")
    for g in GROUPS:
        f = t[g].to_numpy(bool)
        row = _row(t, f, {"group": g, "bucket": "all", "segment": "all"}, 0, n_boot)
        x = t[f]
        row.update({"ratio_median": float(x.ratio.median()), "ratio_share_above_1": float((x.ratio > 1).mean()), "y3_mean_excess": float(y3x[f].mean()),
                    "flag_rate_by_bucket": {f"{a}-{b}": float(t.loc[t.bucket == bi, g].mean()) for bi, (a, b) in enumerate(BUCKETS)}})
        pooled.append(row)
    return cells, {"cells": len(cells), "eligible": len(el), "screened": sum(c["p_screen"] < SCREEN for c in el), "discoveries": int(np.sum(keep)) if el else 0, "pooled": pooled}


def own_range_control(t: pd.DataFrame, n_boot: int = 1000) -> dict:
    """Post-hoc diagnostic (not part of the rule's grid): volatility clusters, so a spike bar that is itself wide is followed by a wide bar anyway.
    Excess is recomputed against non-spike bars of the same slot, segment and decile of the bar's own range relative to the slot median."""
    x = t[t.own.notna()].copy()
    x["dec"] = pd.qcut(x.own, 10, labels=False, duplicates="drop")
    base = x[~x.spike].groupby(["slot", "segment", "dec"]).y.mean().rename("b2")
    x = x.join(base, on=["slot", "segment", "dec"])
    x["ex2"] = x.y - x.b2
    x = x[x.ex2.notna()]
    out = {}
    for g in GROUPS:
        f = x[g].to_numpy(bool)
        m, lo, hi = day_block_bootstrap_ci(x.ex2.to_numpy()[f], x.d.to_numpy()[f], n_boot=n_boot)
        out[g] = {"n": int(f.sum()), "mean_excess_log": m, "ci95": [lo, hi]}
    return out
