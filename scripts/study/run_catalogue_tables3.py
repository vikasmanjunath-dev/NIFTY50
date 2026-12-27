"""Third batch of catalogue tables (sympathy, unexplained moves), rules 11-12 of docs/CATALOGUE_RULE.md. Nothing after 2025-11-13 is read.
Run: python3 scripts/study/run_catalogue_tables3.py   (writes reports/catalogue_tables3.json)"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parents[2]), str(Path(__file__).resolve().parent)]
from explore_next_candle import load  # noqa: E402
from nifty_analyser.config import DATA_RAW_DIR, REPORTS_DIR  # noqa: E402
from run_catalogue_tables import END, FIT_END, GROUPS, OPEN, S, boot, group_rank, trailing_median  # noqa: E402


def main() -> None:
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
    O, H, L, C = (cube[c] for c in ("open", "high", "low", "close"))
    R = (H - L) / O
    XR = R / trailing_median(R)
    days_a = np.array(days)
    day_i = {v: i for i, v in enumerate(days)}

    industry: dict[str, str] = {}
    for f in sorted((DATA_RAW_DIR / "index_lists").glob("*/*.csv")):
        t = pd.read_csv(f)
        if {"Symbol", "Industry"} <= set(t.columns):
            industry.update(zip(t.Symbol, t.Industry))
    ind = np.array([industry.get(n.replace("_", "-"), industry.get(n, "")) for n in names])

    ann = pd.read_parquet(DATA_RAW_DIR / "announcements_nifty50.parquet", columns=["instrument_id", "available_time", "category"])
    t = ann.available_time.dt.tz_convert("Asia/Kolkata")
    ann["day"], ann["min"] = t.dt.strftime("%Y-%m-%d"), t.dt.hour * 60 + t.dt.minute + t.dt.second / 60
    ann["symbol"] = ann.instrument_id.str.replace("NSE:", "")
    ann = ann[(ann.day >= "2021-12-31") & (ann.day <= END) & ann.symbol.isin(names)].copy()
    ann["group"] = group_rank(ann.category)
    # own[day, name]: earliest minute (from previous close) at which the stock had a filing that bears on that session
    own = np.full((D, N), np.inf)
    ni = ann.symbol.map({v: i for i, v in enumerate(names)}).to_numpy()
    pos = np.searchsorted(days_a, ann.day.to_numpy(), side="left")
    on = ann.day.isin(day_i).to_numpy()
    late = on & (ann["min"] >= OPEN + 375).to_numpy()
    sess = pos + late
    when = np.where(on & ~late, ann["min"].to_numpy() - OPEN, -1.0)
    for s, n_, m in zip(sess, ni, when):
        if s < D:
            own[s, n_] = min(own[s, n_], m)

    # ---- 11. sympathy
    res = ann[(ann.group == 0) & ann.day.isin(day_i) & (ann["min"] >= OPEN) & (ann["min"] < OPEN + 375)].sort_values("min")
    res = res.drop_duplicates(["symbol", "day"])
    results_day = np.zeros((D, N), bool)
    for s, n_ in zip(sess[(ann.group == 0).to_numpy()], ni[(ann.group == 0).to_numpy()]):
        if s < D:
            results_day[s, n_] = True
    rows = []
    for r in res.itertuples():
        i, me = day_i[r.day], names.index(r.symbol)
        k = int((r.min - OPEN) // 5)
        peers = np.flatnonzero((ind == ind[me]) & (ind != ""))
        peers = peers[(peers != me) & ~np.isfinite(own[i, peers])]
        if not len(peers) or k > 61:
            continue
        ctrl, j = [], i - 1
        while j >= 0 and len(ctrl) < 5:
            if not results_day[j, ind == ind[me]].any():
                ctrl.append(j)
            j -= 1
        if len(ctrl) < 5:
            continue
        row = {"day": r.day}
        for key, cols in (("first_two_bars", [k, k + 1]), ("next_hour", list(range(k + 2, k + 14)))):
            here = XR[np.ix_([i], cols, peers)]
            there = XR[np.ix_(ctrl, cols, peers)]
            if np.isnan(here).all() or np.isnan(there).all():
                break
            row[key] = float(np.nanmedian(np.nanmean(here, axis=1)))
            row[key + "_usual"] = float(np.nanmedian(np.nanmean(there, axis=1)))
        else:
            rows.append(row)
    x = pd.DataFrame(rows)
    rng = np.random.default_rng(0)
    sym = {}
    for key in ("first_two_bars", "next_hour"):
        sym[key] = {}
        for period, part in (("fit", x[x.day <= FIT_END]), ("check", x[x.day > FIT_END])):
            diff = (part[key] - part[key + "_usual"]).to_numpy()
            sym[key][period] = {"events": len(part), "peer_median_x": round(float(part[key].median()), 3), "matched_x": round(float(part[key + "_usual"].median()), 3),
                                "mean_excess": round(float(diff.mean()), 3), "ci95": boot(part.day.to_numpy(), lambda i: diff[i].mean(), rng)}
        sym[key]["pass"] = all(sym[key][p]["ci95"][0] > 0 for p in ("fit", "check"))

    # ---- 12. unexplained moves
    ends = np.arange(8, S, 4)                            # windows of bars [e-4, e), from 09:35
    with np.errstate(invalid="ignore"):
        ret = np.stack([C[:, e - 1, :] / O[:, e - 4, :] - 1 for e in ends], axis=1)
        have = (~np.isnan(ret)).sum(axis=2, keepdims=True)
        adj = ret - np.where(have > 0, np.nansum(ret, axis=2, keepdims=True) / np.maximum(have, 1), np.nan)
        big = (np.abs(ret) >= 3 * trailing_median(np.abs(ret))) & (np.abs(adj) >= 3 * trailing_median(np.abs(adj)))
    filed = own[:, None, :] <= (ends * 5)[None, :, None]
    moves = {}
    for period, sel in (("fit", days_a <= FIT_END), ("check", days_a > FIT_END)):
        m = big[sel]
        moves[period] = {"moves": int(m.sum()), "with_filing": round(float(filed[sel][m].mean()), 3),
                         "any_window_with_filing": round(float(filed[sel][~np.isnan(ret[sel])].mean()), 3)}
    out = {"names_with_industry": int((ind != "").sum()), "sympathy": sym, "unexplained_moves": moves}
    (REPORTS_DIR / "catalogue_tables3.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
