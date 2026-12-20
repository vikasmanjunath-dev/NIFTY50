"""Pattern grid qualified by context (T-185). Procedure fixed in docs/INTRADAY_RULE.md section 15 before the first run. Descriptive context only."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.eval import intraday_pattern_grid as g
from nifty_analyser.eval.intraday_stats import bh_fdr, day_block_bootstrap_ci
from nifty_analyser.features.intraday_context import CONTEXTS


def run(prep: pd.DataFrame, flags: pd.DataFrame, ctx: pd.DataFrame, cost: pd.Series, n_perm: int = 2000, n_boot: int = 1000, log=None) -> tuple[list[dict], dict]:
    """One grid per context on the bars in that context (so the matched baseline is context-matched), then one BH-FDR 5% family over all eligible cells."""
    cells = []
    for name in CONTEXTS:
        sub = prep.assign(usable=prep["usable"] & ctx[name].reindex(prep.index).fillna(False).astype(bool))
        c, m = g.grid(sub, flags, cost, "5m", n_perm=n_perm, n_boot=n_boot, fdr=False)
        for x in c:
            x["context"] = name
        cells += c
        if log:
            log(f"context {name}: {m}")
    eligible = [c for c in cells if "p" in c]
    keep = bh_fdr([c["p"] for c in eligible], 0.05) if eligible else []
    for c, k in zip(eligible, keep):
        c["class"] = "E2" if k else "E1"
    return cells, {"cells": len(cells), "eligible": len(eligible), "screened": sum(c["p_screen"] < g.SCREEN for c in eligible), "discoveries": int(np.sum(keep)) if eligible else 0}


def context_alone(prep: pd.DataFrame, ctx: pd.DataFrame, n_boot: int = 1000) -> list[dict]:
    """Mean 15-minute gross return (bps) of the bars in each context against all bars of the same bucket, segment and volatility tercile."""
    P = prep[prep["usable"]]
    ex = (P["r"] - P.groupby(["bucket", "segment", "tercile"])["r"].transform("mean")).to_numpy()
    rows = []
    for name in CONTEXTS:
        m = ctx[name].reindex(P.index).fillna(False).to_numpy(bool)
        row = {"context": name, "bars": int(m.sum()), "stocks": int(P["symbol"][m].nunique()), "share_of_bars": float(m.mean())}
        if m.sum() >= g.MIN_N:
            mean, lo, hi = day_block_bootstrap_ci(ex[m], P["dcode"].to_numpy()[m], n_boot=n_boot)
            row.update({"mean_excess_bps": mean * 1e4, "ci95_bps": [lo * 1e4, hi * 1e4]})
        rows.append(row)
    return rows
