"""Range clock (T-173, KR8.3): how wide will the rest of today's range be, as 10/50/90% quantiles at 10:30, 11:30 and 13:00.
Procedure fixed in docs/INTRADAY_RULE.md section 10 before the first run. Descriptive context; nothing is adopted on one window."""
from __future__ import annotations

import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST, slots
from nifty_analyser.eval.intraday_pattern_grid import SEGMENTS

SNAPS, QS, END, PRESENT = ("10:30", "11:30", "13:00"), (0.1, 0.5, 0.9), "15:10", 0.95
SLOTS = slots("5m")
FEATS = ["log_atr", "log_ewma", "so_far", "ret_abs", "mkt", "snap", "seg"]


def atr_table(daily: pd.DataFrame) -> pd.Series:
    """Mean true range / close over the 14 sessions before each date, indexed (symbol, 'YYYY-MM-DD'). daily: symbol, event_time, high, low, close, prev_close."""
    d = daily.sort_values(["symbol", "event_time"])
    tr = pd.concat([d.high - d.low, (d.high - d.prev_close).abs(), (d.low - d.prev_close).abs()], axis=1).max(axis=1) / d.close
    atr = tr.groupby(d.symbol).transform(lambda s: s.rolling(14, min_periods=10).mean().shift(1))
    day = pd.to_datetime(d.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    return pd.Series(atr.to_numpy(), index=pd.MultiIndex.from_arrays([d.symbol, day]))


def snapshot_table(bars5: pd.DataFrame, daily: pd.DataFrame, segment: dict) -> pd.DataFrame:
    """One row per (symbol, session, snapshot): target `y` and the candidate's inputs, all known at the snapshot."""
    b = bars5.sort_values(["symbol", "event_time"]).copy()
    b["ewma"] = ((b.high - b.low) / b.close).groupby(b.symbol).transform(lambda s: s.ewm(span=60, min_periods=20).mean())
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    day, idx = t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M").map({s: i for i, s in enumerate(SLOTS)})
    keep = idx.notna().to_numpy()
    codes, uniq = pd.factorize((b.symbol + "|" + day)[keep])
    cols = {}
    for c in ("open", "high", "low", "close", "ewma"):
        a = np.full((len(uniq), len(SLOTS)), np.nan)
        a[codes, idx[keep].astype(int).to_numpy()] = b[c][keep].to_numpy()
        cols[c] = a
    sym, dstr = (np.array(x) for x in zip(*[u.split("|") for u in uniq]))
    atr = atr_table(daily).reindex(pd.MultiIndex.from_arrays([sym, dstr])).to_numpy()
    cats = {d: i for i, d in enumerate(sorted(set(dstr)))}
    out = []
    j = SLOTS.index(END)
    for k, snap in enumerate(SNAPS):
        i = SLOTS.index(snap)
        H, L = cols["high"], cols["low"]
        ok = (np.isfinite(H[:, :i]).mean(1) >= PRESENT) & (np.isfinite(H[:, i:j + 1]).mean(1) >= PRESENT) & np.isfinite(cols["close"][:, i - 1]) \
            & np.isfinite(cols["ewma"][:, i - 1]) & np.isfinite(cols["open"][:, 0]) & np.isfinite(atr) & (atr > 0)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            so_far = np.nanmax(H[:, :i], 1) - np.nanmin(L[:, :i], 1)
            rem = np.nanmax(H[:, i:j + 1], 1) - np.nanmin(L[:, i:j + 1], 1)
        c_t = cols["close"][:, i - 1]
        f = pd.DataFrame({"symbol": sym, "day": dstr, "snap": k, "atr": atr, "ewma": cols["ewma"][:, i - 1], "y": rem / c_t / atr,
                          "so_far": so_far / c_t / atr, "ret_abs": np.abs(c_t / cols["open"][:, 0] - 1) / atr})[ok]
        f["mkt"] = f.groupby("day")["so_far"].transform("median")
        out.append(f)
    t5 = pd.concat(out, ignore_index=True)
    t5["dcode"] = t5.day.map(cats).astype(int)
    t5["segment"] = t5.symbol.map(segment).fillna("other")
    return t5[np.isfinite(t5.y) & (t5.y > 0)].reset_index(drop=True)


def _X(t: pd.DataFrame) -> pd.DataFrame:
    return pd.DataFrame({"log_atr": np.log(t.atr), "log_ewma": np.log(t.ewma / t.atr), "so_far": t.so_far, "ret_abs": t.ret_abs, "mkt": t.mkt,
                         "snap": t.snap, "seg": t.segment.map({s: i for i, s in enumerate(SEGMENTS)})})[FEATS]


def pinball(y, pred) -> np.ndarray:
    """Per-row mean pinball loss over the three quantiles; pred is (n, 3)."""
    y = np.asarray(y, float)[:, None]
    e, q = y - pred, np.array(QS)[None, :]
    return np.maximum(q * e, (q - 1) * e).mean(1)


def _empirical(train: pd.DataFrame, test: pd.DataFrame, scale: str | None) -> np.ndarray:
    """Per snapshot and segment quantiles of the target (A) or of the target relative to the EWMA (B), applied to each test row."""
    pred = np.full((len(test), 3), np.nan)
    for (k, s), idx in test.groupby(["snap", "segment"]).indices.items():
        tr = train[(train.snap == k) & (train.segment == s)]
        if len(tr) < 100:
            tr = train[train.snap == k]
        v = tr.y if scale is None else tr.y * tr.atr / tr.ewma
        q = np.quantile(v, QS)
        pred[idx] = q[None, :] if scale is None else q[None, :] * (test.ewma.to_numpy()[idx] / test.atr.to_numpy()[idx])[:, None]
    return pred


def _fit(train: pd.DataFrame):
    X = _X(train)
    return [lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=150, learning_rate=0.05, num_leaves=15, min_child_samples=200,
                              n_jobs=4, verbose=-1).fit(X, train.y) for q in QS]


def _predict(models, t: pd.DataFrame) -> np.ndarray:
    return np.sort(np.column_stack([m.predict(_X(t)) for m in models]), axis=1)


def walk_forward(table: pd.DataFrame, first_test: int = 30, step: int = 5, cal: int = 8) -> pd.DataFrame:
    """Test rows with the four prediction sets: pa (time profile x ATR), pb (EWMA), pc (quantile boosting), pcc (conformal widening of pc)."""
    days = sorted(table.dcode.unique())
    done = []
    for b0 in range(first_test, len(days), step):
        block = days[b0:b0 + step]
        d0 = block[0]
        train, test = table[table.dcode < d0], table[table.dcode.isin(block)].copy()
        fit, calib = train[train.dcode < d0 - cal], train[train.dcode >= d0 - cal]
        models = _fit(fit)
        pc, pcal = _predict(models, test), _predict(models, calib)
        pcc = pc.copy()
        for k in range(len(SNAPS)):
            s = np.maximum(pcal[calib.snap.to_numpy() == k, 0] - calib.y.to_numpy()[calib.snap.to_numpy() == k],
                           calib.y.to_numpy()[calib.snap.to_numpy() == k] - pcal[calib.snap.to_numpy() == k, 2])
            if len(s):
                Q = np.quantile(s, min(1.0, np.ceil((len(s) + 1) * 0.8) / len(s)))
                m = test.snap.to_numpy() == k
                pcc[m, 0], pcc[m, 2] = np.minimum(pc[m, 0] - Q, pc[m, 1]), np.maximum(pc[m, 2] + Q, pc[m, 1])
        for name, p in (("pa", _empirical(train, test, None)), ("pb", _empirical(train, test, "ewma")), ("pc", pc), ("pcc", pcc)):
            for i, q in enumerate(QS):
                test[f"{name}_{int(q * 100)}"] = p[:, i]
        done.append(test)
    return pd.concat(done, ignore_index=True)


def _P(t: pd.DataFrame, name: str) -> np.ndarray:
    return t[[f"{name}_{int(q * 100)}" for q in QS]].to_numpy()


def _gain_ci(lc, lb, days, n_boot=1000, seed=0):
    u, inv = np.unique(days, return_inverse=True)
    sc, sb = np.bincount(inv, weights=lc), np.bincount(inv, weights=lb)
    pick = np.random.default_rng(seed).integers(0, u.size, size=(n_boot, u.size))
    g = 1 - sc[pick].sum(1) / sb[pick].sum(1)
    return float(1 - sc.sum() / sb.sum()), float(np.quantile(g, .025)), float(np.quantile(g, .975))


def evaluate(test: pd.DataFrame) -> dict:
    """Losses, relative gain over the better baseline (chosen per snapshot and segment on these test days) with a day-block interval, band coverage."""
    t = test.copy()
    for name in ("pa", "pb", "pc", "pcc"):
        t[f"l_{name}"] = pinball(t.y, _P(t, name))
    t["l_best"] = np.nan
    for (k, s), idx in t.groupby(["snap", "segment"]).indices.items():
        g = t.iloc[idx]
        t.loc[g.index, "l_best"] = g["l_pa"] if g.l_pa.sum() <= g.l_pb.sum() else g["l_pb"]
    cover = lambda g, n: float(((g.y >= g[f"{n}_10"]) & (g.y <= g[f"{n}_90"])).mean())  # noqa: E731
    out = {"rows": len(t), "sessions": int(t.dcode.nunique()), "cells": []}
    for k, snap in enumerate(SNAPS):
        for seg in (*SEGMENTS, "all"):
            g = t[(t.snap == k) & ((t.segment == seg) | (seg == "all"))]
            if g.empty:
                continue
            cell = {"snapshot": snap, "segment": seg, "n": len(g), "stocks": int(g.symbol.nunique()),
                    "pinball": {n: float(g[f"l_{n}"].mean()) for n in ("pa", "pb", "best", "pc", "pcc")},
                    "coverage_80": {n: cover(g, n) for n in ("pa", "pb", "pc", "pcc")}}
            for n in ("pc", "pcc"):
                m, lo, hi = _gain_ci(g[f"l_{n}"].to_numpy(), g.l_best.to_numpy(), g.dcode.to_numpy())
                cell[f"gain_{n}"] = {"gain": m, "ci95": [lo, hi]}
            out["cells"].append(cell)
    pooled = {c["snapshot"]: c for c in out["cells"] if c["segment"] == "all"}
    out["pass_dev_line"] = {n: all(pooled[s][f"gain_{n}"]["gain"] >= 0.03 and pooled[s][f"gain_{n}"]["ci95"][0] > 0 for s in ("10:30", "13:00")) for n in ("pc", "pcc")}
    return out
