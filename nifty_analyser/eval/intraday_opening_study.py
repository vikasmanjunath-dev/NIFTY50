"""Descriptive tables for the opening range and gap study (T-175, rule section 12): rates with 95% day-block intervals, no tests."""
from __future__ import annotations

import numpy as np
import pandas as pd

from nifty_analyser.eval.intraday_pattern_grid import SEGMENTS
from nifty_analyser.eval.intraday_stats import day_block_bootstrap_ci
from nifty_analyser.features.intraday_opening import OR_BARS

GAP_BUCKETS = ((-np.inf, -1.0), (-1.0, -0.5), (-0.5, -0.2), (0.2, 0.5), (0.5, 1.0), (1.0, np.inf))


def rate(values, days) -> dict:
    v = np.asarray(values, float)
    if v.size == 0:
        return {"n": 0}
    m, lo, hi = day_block_bootstrap_ci(v, np.asarray(days), n_boot=1000)
    return {"n": int(v.size), "rate": m, "ci95": [lo, hi]}


def describe(sess: pd.DataFrame, segment: dict) -> dict:
    s = sess[sess.complete & np.isfinite(sess.atr)].copy()
    s["segment"] = s.symbol.map(segment).fillna("other")
    out = {"sessions": int(len(s)), "or": {}, "gap": []}
    for nm, m in OR_BARS.items():
        w = s[f"or{nm}_w_atr"].dropna()
        up, dn = s[f"or{nm}_up_t"] >= 0, s[f"or{nm}_down_t"] >= 0
        first = np.where(up & dn, np.minimum(s[f"or{nm}_up_t"], s[f"or{nm}_down_t"]), np.where(up, s[f"or{nm}_up_t"], s[f"or{nm}_down_t"]))
        broke = up | dn
        d = {"width_atr_quantiles": {seg: dict(zip(("p10", "p25", "p50", "p75", "p90"), map(float, s.loc[s.segment == seg, f"or{nm}_w_atr"].dropna().quantile([.1, .25, .5, .75, .9])))) for seg in SEGMENTS},
             "width_atr_all": dict(zip(("p10", "p25", "p50", "p75", "p90"), map(float, w.quantile([.1, .25, .5, .75, .9])))),
             "share": {"up_only": rate(up & ~dn, s.day), "down_only": rate(~up & dn, s.day), "both": rate(up & dn, s.day), "none": rate(~up & ~dn, s.day)},
             "median_minutes_to_first_break": float(np.median((first[broke.to_numpy()] - m + 1) * 5)),
             "fakeout_given_break": {"up": rate(s.loc[up, f"or{nm}_up_fail"], s.day[up]), "down": rate(s.loc[dn, f"or{nm}_down_fail"], s.day[dn])},
             "retest_given_break": {"up": rate(s.loc[up, f"or{nm}_up_retest"], s.day[up]), "down": rate(s.loc[dn, f"or{nm}_down_retest"], s.day[dn])}}
        out["or"][f"OR{nm}"] = d
    for lo, hi in GAP_BUCKETS:
        g = s[(s.gap_atr >= lo) & (s.gap_atr < hi)]
        row = {"bucket_atr": [None if np.isinf(lo) else lo, None if np.isinf(hi) else hi], **rate(g.gap_filled.astype(float), g.day)}
        f = g[g.gap_filled]
        row["median_minutes_to_fill"] = float(np.median(f.gap_fill_t * 5)) if len(f) else None
        row["filled_in_first_bar"] = float((f.gap_fill_t == 0).mean()) if len(f) else None
        out["gap"].append(row)
    return out
