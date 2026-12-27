"""Do the desk cards' filing numbers hold up? Rules in docs/SUPPORT_RULE.md (committed first). Nothing after 2025-11-13 is read.
Run: python3 scripts/study/run_card_checks.py   (writes reports/card_checks.json)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
from explore_next_candle import load  # noqa: E402  (drops everything after 2025-11-13)
from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR  # noqa: E402
from run_catalogue_tables import BUCKETS, END, FIT_END, GROUPS, OPEN, OTHER, S, auc, boot, group_rank, trailing_median  # noqa: E402


def mean(x):
    with np.errstate(invalid="ignore"):
        c = (~np.isnan(x)).sum(axis=1)
        return np.where(c > 0, np.nansum(x, axis=1) / np.maximum(c, 1), np.nan)


def events(days: list[str], names: list[str]) -> pd.DataFrame:
    """Rule 1's events: filings of one stock under 30 minutes apart, placed on the session and bar they react in."""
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
    days_a = np.array(days)
    inside = e.day.isin(days) & (e["min"] >= OPEN) & (e["min"] < OPEN + 375)
    e["slot"] = np.where(inside, (e["min"] - OPEN) // 5, -1).astype(int)
    e["di"] = np.searchsorted(days_a, e.day.to_numpy(), side="left") + (e.day.isin(days) & (e["min"] >= OPEN + 375)).to_numpy()
    e = e[(e.di < len(days)) & (e.day >= "2022-01-01")].copy()
    e["ni"] = e.symbol.map({v: i for i, v in enumerate(names)})
    e["bucket"] = np.select([e.slot < 0, e["min"] < 600, e["min"] < 810], [BUCKETS[3], BUCKETS[0], BUCKETS[1]], BUCKETS[2])
    return e


def main() -> None:
    rng = np.random.default_rng(0)
    tables = json.loads((REPORTS_DIR / "catalogue_tables.json").read_text())
    d = load()
    d["symbol"] = d.symbol.str.replace("NSE:", "")
    days, names = sorted(d.day.unique()), sorted(d.symbol.unique())
    D, N = len(days), len(names)
    at = (d.day.map({v: i for i, v in enumerate(days)}).to_numpy(), d.slot.to_numpy(), d.symbol.map({v: i for i, v in enumerate(names)}).to_numpy())
    cube = {}
    for col in ("open", "high", "low", "close"):
        a = np.full((D, S, N), np.nan)
        a[at] = d[col].to_numpy(float)
        cube[col] = a
    R = (cube["high"] - cube["low"]) / cube["open"]
    XR = R / trailing_median(R)
    r15 = mean(XR[:, :3])
    fit_day = np.array([x <= FIT_END for x in days])
    thr_bar, thr_15 = float(np.nanquantile(XR[fit_day], 0.9)), float(np.nanquantile(r15[fit_day], 0.9))
    e = events(days, names)
    di, sl, ni = e.di.to_numpy(), e.slot.to_numpy(), e.ni.to_numpy()

    def bar(k):
        j = sl + k
        ok = (sl >= 0) & (j >= 0) & (j < S)
        v = np.full(len(e), np.nan)
        v[ok] = XR[di[ok], j[ok], ni[ok]]
        return v

    two = np.fmax(bar(0), bar(1))
    e["moved"] = np.where(sl >= 0, np.where(~np.isnan(two) & (sl <= 73), (two >= thr_bar).astype(float), np.nan),
                          np.where(~np.isnan(r15[di, ni]), (r15[di, ni] >= thr_15).astype(float), np.nan))
    for k in (0, 3):
        e[f"bar_plus_{k}"] = bar(k)
    e["overnight_first15"] = np.where(sl < 0, r15[di, ni], np.nan)
    q = e.dropna(subset=["moved"])
    fit, chk = q[q.day <= FIT_END], q[q.day > FIT_END]
    out: dict = {"window": {"fit_end": FIT_END, "end": END}}

    # 1. what the score's parts add
    card = {(r["group"], r["bucket"]): r["score"] for r in tables["impact"]["table"]}
    by_g = fit.groupby(["group", fit.slot < 0]).moved.mean().to_dict()
    by_b = fit.groupby("bucket").moved.mean().to_dict()
    out["score_parts"] = {}
    for where, part in (("in hours", chk[chk.slot >= 0]), ("outside hours", chk[chk.slot < 0])):
        p = {"type_and_time": [card.get((g, b)) for g, b in zip(part.group, part.bucket)],
             "type": [by_g.get((g, o), np.nan) for g, o in zip(part.group, part.slot < 0)],
             "time": [by_b.get(b, np.nan) for b in part.bucket]}
        p = {k: np.array([np.nan if x is None else x for x in v], float) for k, v in p.items()}
        ok = ~np.isnan(p["type_and_time"]) & ~np.isnan(p["type"])
        y, day, p = part.moved.to_numpy()[ok], part.day.to_numpy()[ok], {k: v[ok] for k, v in p.items()}
        res = {"n": int(ok.sum()), "auc": {k: round(auc(y, v), 3) for k, v in p.items()}}
        for a, b in (("type_and_time", "type"), ("type", "time")):
            diff = lambda i, a=a, b=b: auc(y[i], p[a][i]) - auc(y[i], p[b][i])  # noqa: E731
            res[f"{a}_minus_{b}"] = {"diff": round(diff(np.arange(len(y))), 3), "ci95": boot(day, diff, rng)}
        out["score_parts"][where] = res

    # 2. each shown score against 2025
    cells = []
    for r in tables["impact"]["table"]:
        part = chk[(chk.group == r["group"]) & (chk.bucket == r["bucket"])]
        if r["score"] is None or len(part) < 30:
            continue
        y, day = part.moved.to_numpy(), part.day.to_numpy()
        ci = boot(day, lambda i: y[i].mean(), rng)
        share, s = float(y.mean()), r["score"] / 100
        cells.append({"group": r["group"], "bucket": r["bucket"], "score": r["score"], "share_2025": round(100 * share), "n": len(part),
                      "ci95": [round(100 * c) for c in ci], "unstable": abs(share - s) > 0.10 and not ci[0] <= s <= ci[1]})
    out["score_cells"] = cells

    # 3. size multiples
    size = []
    for g in [g for g, _ in GROUPS] + [OTHER]:
        for k in ("bar_plus_0", "bar_plus_3", "overnight_first15"):
            x = e[(e.group == g)].dropna(subset=[k])
            a, b = x[x.day <= FIT_END], x[x.day > FIT_END]
            if len(a) < 30 or len(b) < 30:
                size.append({"group": g, "at": k, "n": [len(a), len(b)], "verdict": "too few to check"})
                continue
            v, day = b[k].to_numpy(), b.day.to_numpy()
            ci, m, mb = boot(day, lambda i: np.median(v[i]), rng), float(a[k].median()), float(np.median(v))
            bad = abs(mb / m - 1) > 0.20 and not ci[0] <= m <= ci[1]
            size.append({"group": g, "at": k, "n": [len(a), len(b)], "fit": round(m, 2), "check": round(mb, 2), "ci95": [round(c, 2) for c in ci],
                         "verdict": "unstable" if bad else "stable"})
    out["size"] = size

    # 4. price before a filing, per period
    close, O = cube["close"], cube["open"]
    news = np.zeros((D, N), bool)
    news[di, ni] = True
    with np.errstate(invalid="ignore", divide="ignore"):
        pre = np.full((D, S, N), np.nan)
        pre[:, 4:] = close[:, 3:-1] / O[:, :-4] - 1
        have = (~np.isnan(pre)).sum(axis=2, keepdims=True)
        adj = pre - np.where(have > 0, np.nansum(pre, axis=2, keepdims=True) / np.maximum(have, 1), np.nan)
        ua, ub = trailing_median(np.abs(pre)), trailing_median(np.abs(adj))
        big = (np.abs(pre) >= 3 * ua) & (np.abs(adj) >= 3 * ub)
        valid = ~np.isnan(pre) & ~np.isnan(ua)
    quiet = valid & ~news[:, None, :]
    out["price_before"] = {}
    for period, sel in (("fit", fit_day), ("check", ~fit_day)):
        s_ = sel[:, None, None]
        base = (big & quiet & s_).sum(axis=0) / np.where((n := (quiet & s_).sum(axis=0)) > 0, n, np.nan)
        m = (sl >= 4) & valid[di, np.maximum(sl, 0), ni] & sel[di]
        a, b = float(big[di[m], sl[m], ni[m]].mean()), float(np.nanmean(base[sl[m], ni[m]]))
        out["price_before"][period] = {"events": int(m.sum()), "share": round(a, 4), "matched": round(b, 4), "excess": round(a - b, 4)}

    (REPORTS_DIR / "card_checks.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out["score_parts"]))
    for c in cells:
        print(c["group"][:14], c["bucket"], c["score"], c["share_2025"], c["n"], c["ci95"], "UNSTABLE" if c["unstable"] else "")
    for c in size:
        if c["verdict"] != "too few to check":
            print(c["group"][:14], c["at"], c["fit"], c["check"], c["n"], c["verdict"])
    print(out["price_before"])


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
