"""Volume clock (T-172, KR8.2): projected full-day volume with an 80% interval at 10:30, 11:30 and 13:00.
Procedure fixed in docs/INTRADAY_RULE.md section 11 before the first run. Descriptive context; nothing is adopted on one window."""
from __future__ import annotations

import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_pattern_grid import SEGMENTS
from nifty_analyser.eval.intraday_range_clock import END, QS, SLOTS, SNAPS, _gain_ci, atr_table

FEATS = ["log_rvol", "log_share", "trend5", "mkt", "ret_abs", "so_far", "snap", "seg"]
NAMES = ("pa", "pb", "pc", "pcc")


def volume_table(bars5: pd.DataFrame, daily: pd.DataFrame, segment: dict) -> pd.DataFrame:
    """One row per (symbol, session, snapshot): target `y` (body volume), `V` (volume before the snapshot), ADV, profile share and the candidate's inputs."""
    b = bars5.sort_values(["symbol", "event_time"])
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    day, idx = t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M").map({s: i for i, s in enumerate(SLOTS)})
    keep = idx.notna().to_numpy()
    codes, uniq = pd.factorize((b.symbol + "|" + day)[keep])
    cols = {}
    for c in ("open", "high", "low", "close", "volume"):
        a = np.full((len(uniq), len(SLOTS)), np.nan)
        a[codes, idx[keep].astype(int).to_numpy()] = b[c][keep].to_numpy()
        cols[c] = a
    sym, dstr = (np.array(x) for x in zip(*[u.split("|") for u in uniq]))
    j = SLOTS.index(END)
    full = np.isfinite(cols["volume"][:, :j + 1]).all(1) & np.isfinite(cols["high"][:, :j + 1]).all(1)
    s = pd.DataFrame({"symbol": sym, "day": dstr, "Y": cols["volume"][:, :j + 1].sum(1), "full": full})
    s["atr"] = atr_table(daily).reindex(pd.MultiIndex.from_arrays([sym, dstr])).to_numpy()
    for k, snap in enumerate(SNAPS):
        i = SLOTS.index(snap)
        s[f"V{k}"] = cols["volume"][:, :i].sum(1)
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            s[f"so{k}"] = (np.nanmax(cols["high"][:, :i], 1) - np.nanmin(cols["low"][:, :i], 1)) / cols["close"][:, i - 1]
        s[f"ret{k}"] = np.abs(cols["close"][:, i - 1] / cols["open"][:, 0] - 1)
    s = s[s.full & (s.Y > 0)].sort_values(["symbol", "day"]).reset_index(drop=True)
    g = s.groupby("symbol")["Y"]
    s["adv"] = g.transform(lambda x: x.rolling(20, min_periods=10).mean().shift(1))
    s["trend5"] = g.transform(lambda x: x.rolling(5, min_periods=3).mean().shift(1)) / s["adv"]
    out = []
    for k in range(len(SNAPS)):
        s[f"share{k}"] = (s[f"V{k}"] / s["Y"]).groupby(s["symbol"]).transform(lambda x: x.rolling(60, min_periods=10).median().shift(1))
        f = pd.DataFrame({"symbol": s.symbol, "day": s.day, "snap": k, "y": s.Y, "V": s[f"V{k}"], "adv": s.adv, "share": s[f"share{k}"], "trend5": s.trend5,
                          "ret_abs": s[f"ret{k}"] / s.atr, "so_far": s[f"so{k}"] / s.atr})
        f = f[np.isfinite(f.adv) & np.isfinite(f.share) & (f.share > 0) & (f.V > 0) & np.isfinite(f.ret_abs) & np.isfinite(f.so_far) & np.isfinite(f.trend5)].copy()
        f["log_rvol"], f["log_share"] = np.log(f.V / (f.adv * f.share)), np.log(f.share)
        f["mkt"] = f.groupby("day")["log_rvol"].transform("median")
        out.append(f)
    t5 = pd.concat(out, ignore_index=True)
    t5["dcode"] = t5.day.map({d: i for i, d in enumerate(sorted(t5.day.unique()))}).astype(int)
    t5["segment"] = t5.symbol.map(segment).fillna("other")
    return t5


def _X(t: pd.DataFrame) -> pd.DataFrame:
    x = t.assign(seg=t.segment.map({s: i for i, s in enumerate(SEGMENTS)}), trend5=np.log(t.trend5))
    return x[FEATS]


def _empirical(train: pd.DataFrame, test: pd.DataFrame, which: str) -> np.ndarray:
    """A: ADV x quantiles of y/ADV. B: V/share x quantiles of y*share/V. Per snapshot and segment from earlier sessions."""
    pred = np.full((len(test), 3), np.nan)
    base = (test.adv if which == "a" else test.V / test.share).to_numpy()
    for (k, s), ix in test.groupby(["snap", "segment"]).indices.items():
        tr = train[(train.snap == k) & (train.segment == s)]
        if len(tr) < 100:
            tr = train[train.snap == k]
        ratio = tr.y / tr.adv if which == "a" else tr.y * tr.share / tr.V
        pred[ix] = np.quantile(ratio, QS)[None, :] * base[ix][:, None]
    return pred


def _fit(train: pd.DataFrame):
    X, y = _X(train), np.log(train.y / train.adv)
    return [lgb.LGBMRegressor(objective="quantile", alpha=q, n_estimators=150, learning_rate=0.05, num_leaves=15, min_child_samples=200, n_jobs=4, verbose=-1).fit(X, y) for q in QS]


def _predict(models, t: pd.DataFrame) -> np.ndarray:
    return np.sort(np.column_stack([m.predict(_X(t)) for m in models]), axis=1)   # log(y / adv)


def walk_forward(table: pd.DataFrame, first_test: int = 30, step: int = 5, cal: int = 8) -> pd.DataFrame:
    days = sorted(table.dcode.unique())
    done = []
    for b0 in range(first_test, len(days), step):
        block = days[b0:b0 + step]
        d0 = block[0]
        train, test = table[table.dcode < d0], table[table.dcode.isin(block)].copy()
        fit, calib = train[train.dcode < d0 - cal], train[train.dcode >= d0 - cal]
        models = _fit(fit)
        lc, lcal = _predict(models, test), _predict(models, calib)
        lcc, ly = lc.copy(), np.log(calib.y.to_numpy() / calib.adv.to_numpy())
        for k in range(len(SNAPS)):
            m = calib.snap.to_numpy() == k
            sc = np.maximum(lcal[m, 0] - ly[m], ly[m] - lcal[m, 2])
            if len(sc):
                Q, mt = np.quantile(sc, min(1.0, np.ceil((len(sc) + 1) * 0.8) / len(sc))), test.snap.to_numpy() == k
                lcc[mt, 0], lcc[mt, 2] = np.minimum(lc[mt, 0] - Q, lc[mt, 1]), np.maximum(lc[mt, 2] + Q, lc[mt, 1])
        adv = test.adv.to_numpy()[:, None]
        for name, p in (("pa", _empirical(train, test, "a")), ("pb", _empirical(train, test, "b")), ("pc", np.exp(lc) * adv), ("pcc", np.exp(lcc) * adv)):
            for i, q in enumerate(QS):
                test[f"{name}_{int(q * 100)}"] = p[:, i]
        done.append(test)
    return pd.concat(done, ignore_index=True)


def evaluate(test: pd.DataFrame) -> dict:
    t = test.copy()
    for n in NAMES:
        t[f"e_{n}"] = (t[f"{n}_50"] - t.y).abs() / t.y
    t["e_best"] = np.nan
    for _, ix in t.groupby(["snap", "segment"]).indices.items():
        g = t.iloc[ix]
        t.loc[g.index, "e_best"] = g["e_pa"] if g.e_pa.sum() <= g.e_pb.sum() else g["e_pb"]
    cover = lambda g, n: float(((g.y >= g[f"{n}_10"]) & (g.y <= g[f"{n}_90"])).mean())  # noqa: E731
    out = {"rows": len(t), "sessions": int(t.dcode.nunique()), "cells": []}
    for k, snap in enumerate(SNAPS):
        for seg in (*SEGMENTS, "all"):
            g = t[(t.snap == k) & ((t.segment == seg) | (seg == "all"))]
            if g.empty:
                continue
            cell = {"snapshot": snap, "segment": seg, "n": len(g), "stocks": int(g.symbol.nunique()), "mape": {n: float(g[f"e_{n}"].mean()) for n in (*NAMES, "best")},
                    "coverage_80": {n: cover(g, n) for n in NAMES}}
            for n in ("pc", "pcc"):
                m, lo, hi = _gain_ci(g[f"e_{n}"].to_numpy(), g.e_best.to_numpy(), g.dcode.to_numpy())
                cell[f"gain_{n}"] = {"gain": m, "ci95": [lo, hi]}
            out["cells"].append(cell)
    seg_cells = [c for c in out["cells"] if c["snapshot"] == "10:30" and c["segment"] != "all"]
    pooled = next(c for c in out["cells"] if c["snapshot"] == "10:30" and c["segment"] == "all")
    out["pass_dev_line"] = {}
    for n in ("pc", "pcc"):
        cov = all(0.75 <= c["coverage_80"][n] <= 0.85 for c in seg_cells)
        gain = pooled[f"gain_{n}"]["gain"] >= 0.10 and pooled[f"gain_{n}"]["ci95"][0] > 0
        out["pass_dev_line"][n] = {"coverage_75_85_each_segment": bool(cov), "mape_gain_10pct_interval_above_zero": bool(gain), "pass": bool(cov and gain)}
    return out
