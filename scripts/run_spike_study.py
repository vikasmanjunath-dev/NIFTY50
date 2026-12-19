"""T-177 study: after a volume spike, does the next 5-minute bar's range expand? Rule fixed in docs/INTRADAY_RULE.md (descriptive, no signal).

For every session with >= 20 earlier sessions, flag spikes (volume z >= 3 against the slot profile of earlier sessions, usable slots only, 09:15 and the closing
slots excluded) and compare the next bar's range/this bar's range for spikes and absorption bars against all other bars of the same slot.
Reports n, the mean log ratio, a day-block bootstrap interval and a day-permutation p-value per group; BH-FDR across groups. Run: python3 scripts/run_spike_study.py"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from nifty_analyser.data.intraday_bars import CLOSING, IST
from nifty_analyser.eval.intraday_stats import bh_fdr, day_block_bootstrap_ci, day_permutation_pvalue
from nifty_analyser.features import intraday_spikes as sp
from nifty_analyser.features.intraday_volume import profile


def main():
    m5 = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data/raw/intraday_bars/interval=5m/*.parquet"))))
    day = pd.to_datetime(m5.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    days = sorted(day.unique())
    out = []
    for d in days[20:]:
        bars = m5[day == d].sort_values(["symbol", "event_time"])
        fl = sp.flags(bars, profile(m5[day < d], d), sp.median_range(m5[day < d], d))
        b = bars.merge(fl, on=["symbol", "event_time"])
        b["rng"] = b.high - b.low
        b["next"] = b.groupby("symbol").rng.shift(-1)
        b["slot"] = b.event_time.dt.strftime("%H:%M")
        b["d"] = d
        out.append(b[(b.rng > 0) & (b.next > 0) & ~b.slot.isin(["09:15", *CLOSING]) & b.volume_z.notna()])
    x = pd.concat(out)
    x["y"] = np.log(x.next / x.rng)
    groups, rows = {"spike": x.spike, "absorption": x.absorption}, []
    for name, flag in groups.items():
        f = flag.to_numpy(bool)
        mean, lo, hi = day_block_bootstrap_ci(x.y[f].to_numpy(), x.d[f].to_numpy(), n_boot=1000)
        rows.append({"group": name, "n": int(f.sum()), "stocks": int(x.symbol[f].nunique()), "mean_log_ratio": round(mean, 4), "low": round(lo, 4), "high": round(hi, 4),
                     "baseline": round(float(x.y[~f].mean()), 4), "p": day_permutation_pvalue(f, x.y.to_numpy(), x.d.to_numpy(), n_perm=500)})
    keep = bh_fdr([r["p"] for r in rows])
    for r, k in zip(rows, keep):
        r["fdr5"], r["evidence"] = bool(k), "E1" if k and r["n"] >= 100 else "E0"   # Yahoo store is 60 sessions: E3 is impossible (rule section 1)
    rep = {"task": "T-177", "sessions": len(days) - 20, "rows": rows,
           "note": "ratio = next bar range / this bar range, log scale; baseline = all other bars; descriptive, not a signal"}
    (root / "reports" / "intraday_spikes.json").write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
