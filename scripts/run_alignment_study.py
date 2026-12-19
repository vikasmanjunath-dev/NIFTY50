"""T-186 study: does timeframe alignment at 11:00 say anything about the rest-of-day range or direction? Descriptive; the rule is in docs/INTRADAY_RULE.md.

State per timeframe (nifty_analyser.features.intraday_alignment.state rule) from completed bars only: 5m and 15m series run continuously across sessions,
daily uses completed sessions before today. Outcome A: log(rest-of-day range 11:00-15:10 / the stock's median of its earlier rest-of-day ranges).
Outcome B: does the rest-of-day return (10:55 close to 15:05 bar close) have the sign of the alignment? Intervals: day-block bootstrap (A), Wilson (B).
The store is ~60 sessions, so this is context only (E0-E1). Run: python3 scripts/run_alignment_study.py"""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci, day_permutation_pvalue, wilson_interval
from nifty_analyser.features.intraday_alignment import SLOPE_BARS, SPAN


def load(iv):
    x = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(root / f"data/raw/intraday_bars/interval={iv}/*.parquet"))))
    t = pd.to_datetime(x.event_time).dt.tz_convert(IST)
    return x.assign(day=t.dt.strftime("%Y-%m-%d"), hm=t.dt.strftime("%H:%M")).sort_values(["symbol", "event_time"])


def states(close: pd.Series) -> pd.Series:
    e = close.ewm(span=SPAN, adjust=False).mean()
    s = np.where((close > e) & (e > e.shift(SLOPE_BARS)), 1, np.where((close < e) & (e < e.shift(SLOPE_BARS)), -1, 0))
    s = pd.Series(s, index=close.index)
    s[close.expanding().count() < SPAN + SLOPE_BARS] = 0
    return s


def main():
    m5, m15 = load("5m"), load("15m")
    rows = []
    for sym, g in m5.groupby("symbol"):
        g = g.reset_index(drop=True)
        s5 = pd.Series(states(g.close).to_numpy(), index=g.index)
        g15 = m15[m15.symbol == sym].reset_index(drop=True)
        s15 = pd.Series(states(g15.close).to_numpy(), index=pd.MultiIndex.from_arrays([g15.day, g15.hm]))
        daily = g.groupby("day").close.last()
        sd = pd.Series(states(daily).to_numpy(), index=daily.index).shift(1)   # previous completed session
        rest = g[(g.hm >= "11:00") & (g.hm <= "15:05")].groupby("day").agg(hi=("high", "max"), lo=("low", "min"), last=("close", "last"))
        for d, r in rest.iterrows():
            a = g[(g.day == d) & (g.hm == "10:55")]
            if a.empty or (d, "10:45") not in s15.index or pd.isna(sd.get(d)):
                continue
            rows.append((sym, d, (int(s5[a.index[0]]) + int(s15[(d, "10:45")]) + int(sd[d])) / 3, np.log((r.hi - r.lo) / a.close.iloc[0]) if r.hi > r.lo else np.nan,
                         np.sign(r["last"] - a.close.iloc[0])))
    x = pd.DataFrame(rows, columns=["symbol", "day", "score", "lr", "ret_sign"]).dropna(subset=["lr"])
    x["lr"] = x.lr - x.groupby("symbol").lr.transform(lambda s: s.expanding().median().shift(1))   # versus the stock's earlier typical rest-of-day range
    x = x.dropna(subset=["lr"])
    al = x.score.abs() == 1
    m, lo, hi = day_block_bootstrap_ci(x.lr[al], x.day[al], n_boot=1000)
    m0, lo0, hi0 = day_block_bootstrap_ci(x.lr[~al], x.day[~al], n_boot=1000)
    hit = x[al & (x.ret_sign != 0)]
    k = int((np.sign(hit.score) == hit.ret_sign).sum())
    base = float((x[x.ret_sign != 0].ret_sign > 0).mean())
    rep = {"task": "T-186", "observations": len(x), "aligned": int(al.sum()), "stocks": int(x.symbol.nunique()), "sessions": int(x.day.nunique()),
           "range_log_vs_typical": {"aligned": [round(m, 4), round(lo, 4), round(hi, 4)], "not_aligned": [round(m0, 4), round(lo0, 4), round(hi0, 4)],
                                    "p": day_permutation_pvalue(al.to_numpy(), x.lr.to_numpy(), x.day.to_numpy(), n_perm=500)},
           "direction": {"aligned_n": len(hit), "same_sign_share": round(k / max(len(hit), 1), 4), "wilson": [round(v, 4) for v in wilson_interval(k, len(hit))], "up_day_base_rate": round(base, 4)},
           "note": "state uses the same EMA rule as the live panel; direction agreement is partly by construction (trend persistence); store < 12 months so context only"}
    (root / "reports" / "intraday_alignment.json").write_text(json.dumps(rep, indent=1)); print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main()
