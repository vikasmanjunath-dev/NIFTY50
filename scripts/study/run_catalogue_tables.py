"""Measured tables for the catalogue cards, under docs/CATALOGUE_RULE.md. Nothing after 2025-11-13 is read.
Run: python3 scripts/study/run_catalogue_tables.py   (writes reports/catalogue_tables.json)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
from explore_next_candle import load  # noqa: E402  (drops everything after 2025-11-13)
from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR  # noqa: E402
from nifty_analyser.data.intraday_bars import action_factors  # noqa: E402

END, FIT_END, S, OPEN = "2025-11-13", "2024-12-31", 75, 9 * 60 + 15
COST_BPS, REPS = 20.6, 1000
# highest rank first: an event takes the first group any of its filings matches
GROUPS = [("results / board outcome", r"financial result|outcome of board"), ("order / contract", r"order[s]?/contract|bagging|receiving of order"),
          ("regulatory / legal", r"action\(s\)|litigation|dispute|penalt|news verification|clarification|rumour"),
          ("acquisition / deal", r"acqui|amalgam|merger|sale or disposal|joint venture|agreement|arrangement"),
          ("management change", r"appoint|resign|cessation|change in (?:management|director|auditor)"), ("credit rating", r"credit rating"),
          ("press release", r"press release"), ("analyst meet / presentation", r"analyst|investor (?:meet|presentation)|con\. call"),
          ("routine paperwork", r"loss of share|newspaper|trading window|certificate|esop|esps|allotment")]
OTHER = "other / general updates"
BUCKETS = ("09:15-10:00", "10:00-13:30", "13:30-15:30", "outside hours")


def group_rank(category: pd.Series) -> np.ndarray:
    """Index into GROUPS of the first pattern each category matches; len(GROUPS) when none does."""
    cat = category.str.lower().fillna("")
    hit = np.column_stack([cat.str.contains(p, regex=True).to_numpy() for _, p in GROUPS] + [np.ones(len(cat), bool)])
    return hit.argmax(axis=1)


def trailing_median(cube: np.ndarray, window: int = 60, floor: int = 20) -> np.ndarray:
    """Median of the previous `window` sessions per (slot, name); the current session is never in it."""
    d, s, n = cube.shape
    flat = pd.DataFrame(cube.reshape(d, s * n))
    return flat.rolling(window, min_periods=floor).median().shift(1).to_numpy().reshape(d, s, n)


def boot(day: np.ndarray, stat, rng: np.random.Generator) -> list[float]:
    """95% day-block bootstrap interval of stat(row indices)."""
    u, inv = np.unique(day, return_inverse=True)
    rows = [np.flatnonzero(inv == j) for j in range(len(u))]
    vals = [stat(np.concatenate([rows[j] for j in rng.integers(0, len(u), len(u))])) for _ in range(REPS)]
    return [round(float(v), 4) for v in np.nanpercentile(vals, [2.5, 97.5])]


def quartiles(x: np.ndarray) -> dict:
    x = x[~np.isnan(x)]
    if len(x) < 30:
        return {"n": int(len(x))}
    q = np.percentile(x, [25, 50, 75])
    return {"n": int(len(x)), "q25": round(float(q[0]), 2), "median": round(float(q[1]), 2), "q75": round(float(q[2]), 2)}


def auc(y: np.ndarray, p: np.ndarray) -> float:
    pos = y == 1
    r = pd.Series(p).rank().to_numpy()
    k = pos.sum()
    return float((r[pos].sum() - k * (k + 1) / 2) / (k * (len(y) - k))) if 0 < k < len(y) else float("nan")


def main() -> None:
    rng = np.random.default_rng(0)
    d = load()
    d["symbol"] = d.symbol.str.replace("NSE:", "")
    days, names = sorted(d.day.unique()), sorted(d.symbol.unique())
    D, N = len(days), len(names)
    day_i, name_i = {v: i for i, v in enumerate(days)}, {v: i for i, v in enumerate(names)}
    at = (d.day.map(day_i).to_numpy(), d.slot.to_numpy(), d.symbol.map(name_i).to_numpy())
    cube = {}
    for col in ("open", "high", "low", "close", "volume"):
        a = np.full((D, S, N), np.nan)
        a[at] = d[col].to_numpy(float)
        cube[col] = a
    O, H, L, C, V = (cube[c] for c in ("open", "high", "low", "close", "volume"))
    R = (H - L) / O
    XR = R / trailing_median(R)
    XV = V / np.where((u := trailing_median(V)) > 0, u, np.nan)
    fit_day = np.array([x <= FIT_END for x in days])
    days_a = np.array(days)

    def mean(x, axis=1):
        with np.errstate(invalid="ignore"):
            c = (~np.isnan(x)).sum(axis=axis)
            return np.where(c > 0, np.nansum(x, axis=axis) / np.maximum(c, 1), np.nan)

    r15, v15, v15l = mean(XR[:, :3]), mean(XV[:, :3]), mean(XV[:, 1:3])
    rest, whole = mean(XR[:, 3:]), mean(XR)
    thr_bar = float(np.nanquantile(XR[fit_day], 0.9))
    thr_15 = float(np.nanquantile(r15[fit_day], 0.9))
    thr_rest = float(np.nanquantile(rest[fit_day], 0.8))
    thr_day = float(np.nanquantile(whole[fit_day], 0.8))
    out = {"window": {"fit": ["2022-01-03", FIT_END], "check": ["2025-01-01", END]}, "names": N,
           "thresholds": {"bar_top_tenth": round(thr_bar, 3), "first15_top_tenth": round(thr_15, 3), "rest_top_fifth": round(thr_rest, 3)}}

    # ---- events
    ann = pd.read_parquet(DATA_RAW_DIR / "announcements_nifty50.parquet", columns=["instrument_id", "available_time", "category"])
    t = ann.available_time.dt.tz_convert("Asia/Kolkata")
    ann["day"], ann["min"] = t.dt.strftime("%Y-%m-%d"), t.dt.hour * 60 + t.dt.minute + t.dt.second / 60
    ann["symbol"], ann["t"] = ann.instrument_id.str.replace("NSE:", ""), t
    ann = ann[(ann.day >= "2021-12-31") & (ann.day <= END) & ann.symbol.isin(names)].sort_values(["symbol", "t"]).copy()
    ann["rank"] = group_rank(ann.category)
    new = (ann.symbol != ann.symbol.shift()) | (ann.t - ann.t.shift() > pd.Timedelta(minutes=30))
    e = ann.groupby(new.cumsum()).agg(symbol=("symbol", "first"), day=("day", "first"), min=("min", "first"), rank=("rank", "min"))
    labels = [g for g, _ in GROUPS] + [OTHER]
    e["group"] = [labels[r] for r in e["rank"]]
    inside = e.day.isin(day_i) & (e["min"] >= OPEN) & (e["min"] < OPEN + 375)
    e["slot"] = np.where(inside, (e["min"] - OPEN) // 5, -1).astype(int)
    # session the event reacts in: same day when in hours or before the open, else the next one
    pos = np.searchsorted(days_a, e.day.to_numpy(), side="left")
    after = (e.day.isin(day_i) & (e["min"] >= OPEN + 375)).to_numpy()
    e["di"] = pos + after
    e = e[(e.di < D) & (e.day >= "2022-01-01")].copy()
    e["ni"] = e.symbol.map(name_i)
    inside = e.slot >= 0
    e["bucket"] = np.select([~inside, e["min"] < 600, e["min"] < 810], [BUCKETS[3], BUCKETS[0], BUCKETS[1]], BUCKETS[2])
    di, sl, ni = e.di.to_numpy(), e.slot.to_numpy(), e.ni.to_numpy()

    def bar(a, k):
        j = sl + k
        ok = (sl >= 0) & (j >= 0) & (j < S)
        v = np.full(len(e), np.nan)
        v[ok] = a[di[ok], j[ok], ni[ok]]
        return v

    x0, x1 = bar(XR, 0), bar(XR, 1)
    moved_in = np.where(~np.isnan(np.fmax(x0, x1)) & (sl <= 73), (np.fmax(x0, x1) >= thr_bar).astype(float), np.nan)
    moved_out = np.where(~np.isnan(r15[di, ni]), (r15[di, ni] >= thr_15).astype(float), np.nan)
    e["moved"] = np.where(sl >= 0, moved_in, moved_out)

    # ---- 1. impact score
    q = e.dropna(subset=["moved"])
    fit, chk = q[q.day <= FIT_END], q[q.day > FIT_END]
    cells = fit.groupby(["group", "bucket"]).moved.agg(["mean", "size"])
    by_g = fit.groupby(["group", fit.slot < 0]).moved.agg(["mean", "size"])      # in hours and outside are never pooled
    table = []
    for g in labels:
        for b in BUCKETS:
            n = int(cells["size"].get((g, b), 0))
            if n >= 100:
                share, used, basis = cells["mean"][(g, b)], n, "type and time"
            else:
                key = (g, b == BUCKETS[3])
                used, basis = int(by_g["size"].get(key, 0)), "type"
                share = by_g["mean"].get(key, np.nan)
            table.append({"group": g, "bucket": b, "score": None if used < 30 else int(round(100 * share)), "n": used, "basis": basis})
    score = {(r["group"], r["bucket"]): r["score"] for r in table}
    both = np.fmax(XR[:, :-1], XR[:, 1:])
    quiet_pair = ~np.isnan(both) & fit_day[:, None, None]
    base_in = float((both[quiet_pair] >= thr_bar).mean())
    base_out = float((r15[fit_day][~np.isnan(r15[fit_day])] >= thr_15).mean())
    out["impact"] = {"table": table, "any_moment_score": {"in hours": int(round(100 * base_in)), "outside hours": int(round(100 * base_out))}}
    for name, part in (("in hours", chk[chk.slot >= 0]), ("outside hours", chk[chk.slot < 0])):
        p = np.array([score[(g, b)] if score[(g, b)] is not None else np.nan for g, b in zip(part.group, part.bucket)], float)
        y, day = part.moved.to_numpy()[~np.isnan(p)], part.day.to_numpy()[~np.isnan(p)]
        p = p[~np.isnan(p)]
        ci = boot(day, lambda i: auc(y[i], p[i]), rng)
        out["impact"][name] = {"n_check": int(len(y)), "busy_share": round(float(y.mean()), 3), "auc": round(auc(y, p), 3), "auc_ci95": ci, "pass": ci[0] > 0.60}

    # ---- 2. size
    size = {}
    for g in labels:
        m = (e.group == g).to_numpy()
        size[g] = {f"bar_plus_{k}": quartiles(bar(XR, k)[m]) for k in (0, 1, 3, 12)}
        size[g]["overnight_first15"] = quartiles(r15[di, ni][m & (sl < 0)])
    out["size"] = size

    # ---- 3. gap fill
    day_open = O[:, 0, :]
    last = pd.DataFrame(C.transpose(0, 2, 1).reshape(D * N, S)).ffill(axis=1).iloc[:, -1].to_numpy().reshape(D, N)
    prev = np.vstack([np.full((1, N), np.nan), last[:-1]])
    factors = action_factors(DATA_RAW_DIR / "corporate_actions.json")
    for _, row in factors.iterrows():
        s = str(row.symbol).replace("NSE:", "")
        i = int(np.searchsorted(days_a, pd.Timestamp(row.ex_date).strftime("%Y-%m-%d")))
        if s in name_i and 0 < i < D and pd.Timestamp(row.ex_date).strftime("%Y-%m-%d") >= days[0]:
            prev[i, name_i[s]] *= row.factor            # factor unknown (demerger, rights) gives NaN and drops the day
    gap = day_open / prev - 1
    hi, lo = np.where(np.isnan(H), -np.inf, H).max(axis=1), np.where(np.isnan(L), np.inf, L).min(axis=1)
    filled = np.where(gap > 0, lo <= prev, hi >= prev)
    news = np.zeros((D, N), bool)
    news[di, ni] = True
    gaps = []
    for lo_g, hi_g in ((0.0025, 0.005), (0.005, 0.01), (0.01, 0.02), (0.02, 0.05)):
        for side, sign in (("up", 1), ("down", -1)):
            m = (gap * sign >= lo_g) & (gap * sign < hi_g) & ~news
            row = {"from": lo_g, "to": hi_g, "side": side}
            for period, sel in (("fit", fit_day), ("check", ~fit_day)):
                k = m & sel[:, None]
                row[period] = {"n": int(k.sum()), "filled": round(float(filled[k].mean()), 3) if k.sum() >= 30 else None}
            a, b = row["fit"]["filled"], row["check"]["filled"]
            row["unstable"] = a is None or b is None or abs(a - b) > 0.10
            gaps.append(row)
    out["gap_fill"] = gaps

    # ---- 4. in play
    out["in_play"] = {}
    for variant, vol in (("volume 09:15-09:30", v15), ("volume 09:20-09:30", v15l)):
        rank = np.sqrt(vol * r15)
        res = {}
        for period, sel in (("fit", fit_day), ("check", ~fit_day)):
            hit, base, dd = [], [], []
            for i in np.flatnonzero(sel):
                cand = np.flatnonzero(~np.isnan(rank[i]) & ~np.isnan(rest[i]))
                if len(cand) < 40:
                    continue
                pick = cand[np.argsort(-rank[i, cand])[:5]]
                hit.append((rest[i, pick] >= thr_rest).mean())
                base.append((rest[i, cand] >= thr_rest).mean())
                dd.append(days[i])
            hit, base = np.array(hit), np.array(base)
            res[period] = {"days": len(hit), "picked_stayed_busy": round(float(hit.mean()), 3), "all_names": round(float(base.mean()), 3),
                           "excess_ci95": boot(np.array(dd), lambda j: (hit[j] - base[j]).mean(), rng)}
        res["pass"] = res["check"]["excess_ci95"][0] > 0
        out["in_play"][variant] = res

    # ---- 5. price before the filing
    with np.errstate(invalid="ignore", divide="ignore"):
        pre = np.full((D, S, N), np.nan)                 # return over the 4 bars ending just before slot k
        pre[:, 4:] = C[:, 3:-1] / O[:, :-4] - 1
        have = (~np.isnan(pre)).sum(axis=2, keepdims=True)
        adj = pre - np.where(have > 0, np.nansum(pre, axis=2, keepdims=True) / np.maximum(have, 1), np.nan)
        big = (np.abs(pre) >= 3 * trailing_median(np.abs(pre))) & (np.abs(adj) >= 3 * trailing_median(np.abs(adj)))
        valid = ~np.isnan(pre) & ~np.isnan(trailing_median(np.abs(pre)))
    quiet = valid & ~news[:, None, :]
    with np.errstate(invalid="ignore"):
        base_rate = (big & quiet).sum(axis=0) / np.where((n := quiet.sum(axis=0)) > 0, n, np.nan)   # per (slot, name)
    m = (sl >= 4) & valid[di, np.maximum(sl, 0), ni]
    out["price_before"] = {"events": int(m.sum()), "share_big_before_filing": round(float(big[di[m], sl[m], ni[m]].mean()), 4),
                           "same_stock_and_time_no_filing": round(float(np.nanmean(base_rate[sl[m], ni[m]])), 4)}

    # ---- 6. results days announced in advance
    bm = pd.read_parquet(DATA_RAW_DIR / "board_meetings.parquet")
    bm = bm[bm.is_results]
    day = bm.meeting_date.dt.strftime("%Y-%m-%d")
    seen = bm.available_time.dt.tz_convert("Asia/Kolkata")
    known = seen.dt.strftime("%Y-%m-%d %H:%M") < day + " 09:15"
    flag = np.zeros((D, N), bool)
    for s, dy, k in zip(bm.instrument_id.str.replace("NSE:", ""), day, known):
        if k and dy in day_i and s in name_i:
            flag[day_i[dy], name_i[s]] = True
    out["results_days"] = {}
    for period, sel in (("fit", fit_day), ("check", ~fit_day)):
        m, o = flag & sel[:, None], ~flag & sel[:, None]
        x = whole[m]
        x = x[~np.isnan(x)]
        out["results_days"][period] = {"results": quartiles(x), "other_median": round(float(np.nanmedian(whole[o])), 2),
                                       "share_in_busy_fifth": round(float((x >= thr_day).mean()), 3)}

    # ---- 7. post-results drift (research only)
    lc = np.log(C / O[:, :1])
    lo_ = np.log(O / O[:, :1])

    def adjusted(a):
        have = (~np.isnan(a)).sum(axis=2, keepdims=True)
        return a - np.where(have > 0, np.nansum(a, axis=2, keepdims=True) / np.maximum(have, 1), np.nan)

    market_o = np.nansum(lo_, axis=2) / np.maximum((~np.isnan(lo_)).sum(axis=2), 1)
    market_c = np.nansum(lc, axis=2) / np.maximum((~np.isnan(lc)).sum(axis=2), 1)
    move = (lc - market_c[:, :, None])
    start = (lo_ - market_o[:, :, None])
    m = (e.group == labels[0]).to_numpy() & (sl >= 0) & (sl + 13 < S)
    a, k, b = di[m], sl[m], ni[m]
    first = move[a, k + 1, b] - start[a, k, b]
    nxt = (move[a, k + 13, b] - move[a, k + 1, b]) * np.sign(first) * 1e4 - COST_BPS
    keep = (np.abs(first) > 0.0075) & ~np.isnan(nxt)
    dd, val = days_a[a[keep]], nxt[keep]
    drift = {}
    for period, sel in (("fit", dd <= FIT_END), ("check", dd > FIT_END)):
        v, when = val[sel], dd[sel]
        drift[period] = {"n": int(len(v))}
        if len(v) >= 30:
            drift[period] |= {"mean_net_bps": round(float(v.mean()), 1), "median_net_bps": round(float(np.median(v)), 1),
                              "ci95": boot(when, lambda i: v[i].mean(), rng)}
    drift["pass"] = all("ci95" in drift[p] and drift[p]["ci95"][0] > 0 for p in ("fit", "check"))
    out["post_results_drift"] = drift

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (REPORTS_DIR / "catalogue_tables.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("impact", "size")}))
    print(json.dumps({k: v for k, v in out["impact"].items() if k != "table"}))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
