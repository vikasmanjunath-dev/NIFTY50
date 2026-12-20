"""Day type from the first 30 minutes and intraday HAR-RV (T-174). Procedure fixed in docs/INTRADAY_RULE.md section 13 before the first run.
Descriptive context; nothing is adopted on one window."""
from __future__ import annotations

import warnings

import lightgbm as lgb
import numpy as np
import pandas as pd
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_pattern_grid import SEGMENTS
from nifty_analyser.eval.intraday_range_clock import END, SLOTS, _gain_ci, atr_table

CLASSES = ("range", "trend", "reversal")
FEATS = ["abs_m", "abs_gap", "gap_dir", "or_w", "er30", "vol30", "mkt", "log_atr", "seg"]
HAR = ["l_rv30", "l_lag1", "l_m5", "l_m20"]
J, M = SLOTS.index(END), 5          # bar index of 15:10; index of the 09:40 bar (last of the first 30 minutes)


def day_table(bars5: pd.DataFrame, daily: pd.DataFrame, segment: dict) -> pd.DataFrame:
    """One row per complete (symbol, session): inputs at 09:45, day-type label, and RV pieces."""
    b = bars5.sort_values(["symbol", "event_time"])
    t = pd.to_datetime(b.event_time).dt.tz_convert(IST)
    day, idx = t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M").map({s: i for i, s in enumerate(SLOTS)})
    keep = idx.notna().to_numpy()
    codes, uniq = pd.factorize((b.symbol + "|" + day)[keep])
    A = {}
    for c in ("open", "high", "low", "close", "volume"):
        a = np.full((len(uniq), len(SLOTS)), np.nan)
        a[codes, idx[keep].astype(int).to_numpy()] = b[c][keep].to_numpy()
        A[c] = a
    O, H, L, C, V = (A[k][:, :J + 1] for k in ("open", "high", "low", "close", "volume"))
    sym, dstr = (np.array(x) for x in zip(*[u.split("|") for u in uniq]))
    key = pd.MultiIndex.from_arrays([sym, dstr])
    dd = daily.assign(day=pd.to_datetime(daily.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")).drop_duplicates(["symbol", "day"]).set_index(["symbol", "day"])
    atr, pc = atr_table(daily).reindex(key).to_numpy(), dd["prev_close"].reindex(key).to_numpy()
    full = np.isfinite(C).all(1) & np.isfinite(H).all(1) & np.isfinite(V).all(1) & np.isfinite(O[:, 0]) & np.isfinite(atr) & (atr > 0) & np.isfinite(pc) & (O[:, 0] > 0)
    lr = np.diff(np.log(C), axis=1, prepend=np.log(O[:, :1]))               # bar 0 return is from its open
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        m = C[:, M] / O[:, 0] - 1
        r = C[:, J] / C[:, M] - 1
        rng30 = H[:, :M + 1].max(1) - L[:, :M + 1].min(1)
        rngd = H.max(1) - L.min(1)
        er_day = np.abs(C[:, J] - O[:, 0]) / rngd
        reversal = (np.abs(m) / atr >= 0.25) & (np.sign(r) == -np.sign(m)) & (np.abs(r) >= np.abs(m))
        label = np.where(reversal, 2, np.where(er_day >= 0.5, 1, 0))
        s = pd.DataFrame({"symbol": sym, "day": dstr, "label": label, "abs_m": np.abs(m) / atr, "abs_gap": np.abs(O[:, 0] / pc - 1) / atr,
                          "gap_dir": (O[:, 0] / pc - 1) / atr * np.sign(m), "or_w": rng30 / O[:, 0] / atr,
                          "er30": np.where(rng30 > 0, np.abs(C[:, M] - O[:, 0]) / rng30, 0.0), "v30": V[:, :M + 1].sum(1), "atr": atr,
                          "rv30": (lr[:, :M + 1] ** 2).sum(1), "rv_rest": (lr[:, M + 1:] ** 2).sum(1), "rv_day": (lr ** 2).sum(1)})[full]
    s = s[(s.rv30 > 0) & (s.rv_rest > 0) & (s.rv_day > 0) & (s.v30 > 0)].sort_values(["symbol", "day"]).reset_index(drop=True)
    g = s.groupby("symbol")
    s["vol30"] = np.log(s.v30 / g["v30"].transform(lambda x: x.rolling(20, min_periods=10).mean().shift(1)))
    s["l_rv30"], s["l_lag1"] = np.log(s.rv30), np.log(g["rv_day"].shift(1))
    s["l_m5"] = np.log(g["rv_day"].transform(lambda x: x.rolling(5, min_periods=5).mean().shift(1)))
    s["l_m20"] = np.log(g["rv_day"].transform(lambda x: x.rolling(20, min_periods=10).mean().shift(1)))
    s["base_rest"] = g["rv_rest"].transform(lambda x: x.rolling(20, min_periods=10).mean().shift(1))
    s["y_har"] = np.log(s.rv_rest)
    s["mkt"] = s.groupby("day")["abs_m"].transform("median")
    s["log_atr"] = np.log(s.atr)
    s["dcode"] = s.day.map({d: i for i, d in enumerate(sorted(s.day.unique()))}).astype(int)
    s["segment"] = s.symbol.map(segment).fillna("other")
    return s[np.isfinite(s[FEATS[:-1]]).all(axis=1) & np.isfinite(s[HAR]).all(axis=1) & (s.base_rest > 0)].reset_index(drop=True)


def _X(t: pd.DataFrame) -> pd.DataFrame:
    return t.assign(seg=t.segment.map({s: i for i, s in enumerate(SEGMENTS)}))[FEATS]


def _base_rate(train: pd.DataFrame, test: pd.DataFrame) -> np.ndarray:
    p = np.zeros((len(test), 3))
    for seg, ix in test.groupby("segment").indices.items():
        tr = train[train.segment == seg]
        tr = tr if len(tr) >= 100 else train
        p[ix] = np.bincount(tr.label, minlength=3) / len(tr)
    return p


def _lgb(train, test) -> np.ndarray:
    m = lgb.LGBMClassifier(objective="multiclass", n_estimators=150, learning_rate=0.05, num_leaves=15, min_child_samples=200, n_jobs=4, verbose=-1)
    return m.fit(_X(train), train.label).predict_proba(_X(test))


def _logit(train, test) -> np.ndarray:
    sc = StandardScaler().fit(_X(train).drop(columns="seg"))
    f = lambda t: np.column_stack([sc.transform(_X(t).drop(columns="seg")), pd.get_dummies(t.segment).reindex(columns=list(SEGMENTS), fill_value=0).to_numpy(float)])  # noqa: E731
    return LogisticRegression(C=1.0, max_iter=500).fit(f(train), train.label).predict_proba(f(test))


def _har(train, test) -> tuple[np.ndarray, np.ndarray]:
    X = np.column_stack([np.ones(len(train)), train[HAR].to_numpy()])
    beta = np.linalg.lstsq(X, train.y_har.to_numpy(), rcond=None)[0]
    cand = np.column_stack([np.ones(len(test)), test[HAR].to_numpy()]) @ beta
    bias = float((train.y_har - np.log(train.base_rest)).mean())
    return cand, np.log(test.base_rest.to_numpy()) + bias


def walk_forward(table: pd.DataFrame, first_test: int = 30, step: int = 5) -> pd.DataFrame:
    days = sorted(table.dcode.unique())
    done = []
    for b0 in range(first_test, len(days), step):
        block = days[b0:b0 + step]
        train, test = table[table.dcode < block[0]], table[table.dcode.isin(block)].copy()
        for name, p in (("pb", _base_rate(train, test)), ("pl", _lgb(train, test)), ("pg", _logit(train, test))):
            for k in range(3):
                test[f"{name}_{k}"] = p[:, k]
        test["har_c"], test["har_b"] = _har(train, test)
        done.append(test)
    return pd.concat(done, ignore_index=True)


def _P(t: pd.DataFrame, name: str) -> np.ndarray:
    return t[[f"{name}_{k}" for k in range(3)]].to_numpy()


def brier(t: pd.DataFrame, name: str) -> np.ndarray:
    return ((_P(t, name) - np.eye(3)[t.label.to_numpy()]) ** 2).sum(1)


def logloss(t: pd.DataFrame, name: str) -> np.ndarray:
    return -np.log(np.clip(_P(t, name)[np.arange(len(t)), t.label.to_numpy()], 1e-6, 1))


def _auc(y: np.ndarray, s: np.ndarray) -> float:
    n1 = int(y.sum()); n0 = len(y) - n1
    return float((rankdata(s)[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")


def auc_ci(y: np.ndarray, s: np.ndarray, days: np.ndarray, n_boot: int = 300, seed: int = 0) -> dict:
    u, inv = np.unique(days, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    bounds = np.r_[0, np.cumsum(np.bincount(inv))]
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n_boot):
        pick = rng.integers(0, u.size, u.size)
        ix = np.concatenate([order[bounds[p]:bounds[p + 1]] for p in pick])
        vals.append(_auc(y[ix], s[ix]))
    return {"auc": _auc(y, s), "ci95": [float(np.nanquantile(vals, .025)), float(np.nanquantile(vals, .975))]}


def evaluate(test: pd.DataFrame) -> dict:
    t = test.copy()
    for n in ("pb", "pl", "pg"):
        t[f"br_{n}"], t[f"ll_{n}"] = brier(t, n), logloss(t, n)
    t["se_c"], t["se_b"] = (t.y_har - t.har_c) ** 2, (t.y_har - t.har_b) ** 2
    out = {"rows": len(t), "sessions": int(t.dcode.nunique()), "class_share": {c: float((t.label == k).mean()) for k, c in enumerate(CLASSES)}, "cells": []}
    for seg in (*SEGMENTS, "all"):
        g = t if seg == "all" else t[t.segment == seg]
        if g.empty:
            continue
        d = g.dcode.to_numpy()
        cell = {"segment": seg, "n": len(g), "stocks": int(g.symbol.nunique()),
                "brier": {n: float(g[f"br_{n}"].mean()) for n in ("pb", "pl", "pg")}, "logloss": {n: float(g[f"ll_{n}"].mean()) for n in ("pb", "pl", "pg")},
                "auc": {n: {c: auc_ci((g.label.to_numpy() == k).astype(int), _P(g, n)[:, k], d) for k, c in enumerate(CLASSES)} for n in ("pl", "pg")},
                "brier_gain": {}, "har": {"mse_candidate": float(g.se_c.mean()), "mse_baseline": float(g.se_b.mean())}}
        for n in ("pl", "pg"):
            m, lo, hi = _gain_ci(g[f"br_{n}"].to_numpy(), g.br_pb.to_numpy(), d)
            cell["brier_gain"][n] = {"gain": m, "ci95": [lo, hi]}
        m, lo, hi = _gain_ci(g.se_c.to_numpy(), g.se_b.to_numpy(), d)
        cell["har"]["gain"] = {"gain": m, "ci95": [lo, hi]}
        out["cells"].append(cell)
    pooled = next(c for c in out["cells"] if c["segment"] == "all")
    line = lambda x: bool(x["gain"] >= 0.03 and x["ci95"][0] > 0)  # noqa: E731
    out["pass_dev_line"] = {"day_type_lgbm": line(pooled["brier_gain"]["pl"]), "day_type_logit": line(pooled["brier_gain"]["pg"]), "har_rv": line(pooled["har"]["gain"])}
    return out
