"""T-186 study: when 5m, 15m and daily trend states agree, is the rest of the day's range wider, and does the 15m state persist?
Rule: docs/INTRADAY_RULE.md (descriptive context on the Yahoo store, under 12 months: no cell can reach E3). Run: python3 scripts/study/run_trend_study.py
Writes reports/intraday_trend.json. Cells: time bucket x {rest-of-day range in bps, 15m state unchanged 6 bars later}, aligned (|score| >= 0.75) vs mixed."""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_stats import bh_fdr, day_permutation_pvalue
from nifty_analyser.features.intraday_trend import alignment

BUCKETS = [("09:15", "10:00"), ("10:00", "11:30"), ("11:30", "13:30"), ("13:30", "15:00")]
ROWS_FULL = 70


def load(interval):
    return pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(root / f"data/raw/intraday_bars/interval={interval}/*.parquet"))))


def diff_ci(y, aligned, days, n_boot=1000, seed=0):
    u, inv = np.unique(days, return_inverse=True)
    s = [np.bincount(inv, weights=y * m, minlength=u.size) for m in (aligned, ~aligned)]
    c = [np.bincount(inv, weights=m.astype(float), minlength=u.size) for m in (aligned, ~aligned)]
    pick = np.random.default_rng(seed).integers(0, u.size, size=(n_boot, u.size))
    d = s[0][pick].sum(1) / np.maximum(c[0][pick].sum(1), 1) - s[1][pick].sum(1) / np.maximum(c[1][pick].sum(1), 1)
    return float(np.quantile(d, .025)), float(np.quantile(d, .975))


def main():
    m5, m15 = load("5m"), load("15m")
    d = pd.read_parquet(root / "data/processed/bars500.parquet", columns=["symbol", "event_time", "close"])
    a = alignment(m5, 5, {"15m": m15}, d)
    m5 = m5.merge(a[["symbol", "event_time", "s_15m", "score", "cls"]], on=["symbol", "event_time"])
    m5["day"] = pd.to_datetime(m5.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    m5["slot"] = pd.to_datetime(m5.event_time).dt.tz_convert(IST).dt.strftime("%H:%M")
    m5 = m5.sort_values(["symbol", "day", "event_time"])
    g = m5.groupby(["symbol", "day"], sort=False)
    m5["bars"] = g.close.transform("size")
    # range of the bars after this one, to the close (reverse running max/min)
    m5["rest_hi"] = g.high.transform(lambda s: s[::-1].cummax()[::-1].shift(-1))
    m5["rest_lo"] = g.low.transform(lambda s: s[::-1].cummin()[::-1].shift(-1))
    m5["rest_bps"] = (m5.rest_hi - m5.rest_lo) / m5.close * 1e4
    m5["same15"] = (g.s_15m.shift(-6) == m5.s_15m).astype(float).where(g.s_15m.shift(-6).notna() & m5.s_15m.notna())
    x = m5[(m5.bars >= ROWS_FULL) & m5.cls.notna()]
    cells = []
    for lo, hi in BUCKETS:
        b = x[(x.slot >= lo) & (x.slot < hi)]
        for out in ("rest_bps", "same15"):
            v = b[b[out].notna()]
            al = (v.cls != "mixed").to_numpy()
            if al.sum() < 100 or (~al).sum() < 100:
                cells.append({"bucket": f"{lo}-{hi}", "outcome": out, "n_aligned": int(al.sum()), "n_mixed": int((~al).sum()), "class": "E0"}); continue
            y, dd = v[out].to_numpy(float), v.day.to_numpy()
            lo_ci, hi_ci = diff_ci(y, al, dd)
            cells.append({"bucket": f"{lo}-{hi}", "outcome": out, "n_aligned": int(al.sum()), "n_mixed": int((~al).sum()), "stocks": int(v.symbol.nunique()),
                          "mean_aligned": float(y[al].mean()), "mean_mixed": float(y[~al].mean()), "diff": float(y[al].mean() - y[~al].mean()),
                          "diff_ci95": [lo_ci, hi_ci], "p": day_permutation_pvalue(al, y, dd, n_perm=1000)})
    tested = [c for c in cells if "p" in c]
    keep = bh_fdr([c["p"] for c in tested], 0.05)
    for c, k in zip(tested, keep):  # both the permutation test (BH-FDR 5%) and the day-block interval must exclude "no difference"
        c["class"] = "context: passes BH-FDR 5% and interval excludes 0 (store < 12 months, cannot reach E3)" if k and not c["diff_ci95"][0] <= 0 <= c["diff_ci95"][1] else "E1"
    out = {"rule": "docs/INTRADAY_RULE.md", "store": "Yahoo 5m/15m, %d sessions, %d names" % (m5.day.nunique(), m5.symbol.nunique()), "daily": "bars500, previous sessions only",
           "timeframes": ["5m", "15m", "daily"], "note_persistence": "aligned needs a non-zero 15m state, mixed includes zero states, so the persistence rows partly reflect state definition, not information", "note_3m": "3m only has 7 sessions of 1-minute bars: left out", "cells_tested": len(tested), "cells": cells}
    (root / "reports/intraday_trend.json").write_text(json.dumps(out, indent=1))
    for c in cells:
        print(c["bucket"], c["outcome"], c.get("n_aligned"), "diff", round(c.get("diff", float("nan")), 3), c.get("diff_ci95"), "p", c.get("p"), c["class"][:12])


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
