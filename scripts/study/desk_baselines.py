"""Base rates the desk shows (A1, A2, A11, A17, C5, B1, B4, D6). Descriptive and exploratory: no rule was fixed first.

Reads 5-minute bars and filings from 2022-01-03 to 2025-11-13 only; the holdout from 2025-11-14 is never read.
Writes nifty_analyser/desk/baselines.json, the committed ledger behind every base rate on the desk pages.
    python3 scripts/study/desk_baselines.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
from nifty_analyser.desk.groups import group  # noqa: E402
from nifty_analyser.ops.routes.common import current_symbol  # noqa: E402

END = "2025-11-13"
OPEN = 9 * 60 + 15
OUT = ROOT / "nifty_analyser" / "desk" / "baselines.json"


def bars() -> pd.DataFrame:
    files = sorted((ROOT / "data/raw/intraday_research/interval=5m").glob("*.parquet"))
    d = pd.concat([pd.read_parquet(f, columns=["symbol", "event_time", "open", "high", "low", "close", "volume"]) for f in files], ignore_index=True)
    t = d.event_time.dt.tz_convert("Asia/Kolkata")
    d["day"] = t.dt.strftime("%Y-%m-%d")
    d["slot"] = (t.dt.hour * 60 + t.dt.minute - OPEN) // 5
    return d[(d.day <= END) & d.slot.between(0, 74)].drop(columns="event_time")


def num(v, k=2):
    return None if v is None or not np.isfinite(v) else round(float(v), k)


def main() -> None:
    d = bars()
    names = sorted(d.symbol.unique())
    days = sorted(d.day.unique())
    di, ni = {v: i for i, v in enumerate(days)}, {v: i for i, v in enumerate(names)}
    shape = (len(days), 75, len(names))
    cube = {}
    ix = (d.day.map(di).to_numpy(), d.slot.to_numpy(), d.symbol.map(ni).to_numpy())
    for col in ("open", "high", "low", "close", "volume"):
        a = np.full(shape, np.nan)
        a[ix] = d[col].to_numpy()
        cube[col] = a
    O, H, L, C, V = (cube[c] for c in ("open", "high", "low", "close", "volume"))
    R = (H - L) / O
    usual_r = np.nanmedian(R, axis=0)                     # by slot and name
    usual_v = np.nanmedian(np.where(V > 0, V, np.nan), axis=0)
    XR, XV = R / usual_r, V / usual_v
    top10 = np.nanquantile(XR, 0.9)

    ann = pd.read_parquet(ROOT / "data/raw/announcements_nifty50.parquet", columns=["instrument_id", "available_time", "category"])
    t = ann.available_time.dt.tz_convert("Asia/Kolkata")
    ann["day"], ann["min"] = t.dt.strftime("%Y-%m-%d"), t.dt.hour * 60 + t.dt.minute + t.dt.second / 60
    ann = ann[(ann.day >= "2022-01-01") & (ann.day <= END)].copy()
    raw = ann.instrument_id.str.split(":").str[-1]
    ann["symbol"] = [r if r in ni else current_symbol(i) for r, i in zip(raw, ann.instrument_id)]
    ann = ann[ann.symbol.isin(ni)].sort_values(["symbol", "day", "min"])
    ann["group"] = ann.category.map(group)

    live = ann[(ann["min"] >= OPEN) & (ann["min"] < 15 * 60 + 25) & ann.day.isin(di)]
    gap = live.groupby(["symbol", "day", "group"])["min"].diff()
    live = live[gap.isna() | (gap > 30)]
    ei, ek, es = live.day.map(di).to_numpy(), ((live["min"] - OPEN) // 5).astype(int).to_numpy(), live.symbol.map(ni).to_numpy()

    def at(a, off):
        k = ek + off
        ok = (k >= 0) & (k < 75)
        out = np.full(len(ek), np.nan)
        out[ok] = a[ei[ok], k[ok], es[ok]]
        return out

    moved = np.fmax(at(XR, 0), at(XR, 1))
    train = (live.day <= "2024-12-31").to_numpy()
    groups = {}
    for g in sorted(live.group.unique()):
        m = (live.group == g).to_numpy()
        row = {"n": int(m.sum()), "volume_x": num(np.nanmedian(at(XV, 0)[m]))}
        for off, key in ((0, "bar"), (1, "next"), (3, "after_15m"), (12, "after_1h")):
            row[key] = num(np.nanmedian(at(XR, off)[m]))
        for key, sel in (("train", train), ("check", ~train)):
            v = moved[m & sel]
            v = v[~np.isnan(v)]
            row[f"moved_{key}"], row[f"n_{key}"] = num((v >= top10).mean() if len(v) else np.nan, 3), int(len(v))
        groups[g] = row
    # how well "share of this type that moved, 2022-24" ranks 2025 filings
    from sklearn.metrics import roc_auc_score

    p = live.group.map({g: r["moved_train"] for g, r in groups.items()}).to_numpy(float)
    ok = ~train & ~np.isnan(moved)
    auc = num(roc_auc_score(moved[ok] >= top10, p[ok]), 3)

    # sessions: gap, range, fill
    day_open = O[:, 0, :]
    last = np.full((len(days), len(names)), np.nan)
    for k in range(75):
        last = np.where(np.isnan(C[:, k, :]), last, C[:, k, :])
    prev = np.vstack([np.full((1, len(names)), np.nan), last[:-1]])
    g_ = np.log(day_open / prev)
    g_[np.abs(g_) > 0.15] = np.nan                      # splits and bonuses
    hi, lo = np.nanmax(H, axis=1), np.nanmin(L, axis=1)
    rng = (hi - lo) / day_open
    usual_day = pd.DataFrame(rng).rolling(60, min_periods=20).median().shift(1).to_numpy()
    xday = rng / usual_day
    filled = np.where(g_ > 0, lo <= prev, hi >= prev)

    over = ann[(ann.group != "routine paperwork") & ((ann["min"] >= 15 * 60 + 30) | (ann["min"] < OPEN) | ~ann.day.isin(di))]
    dn = np.array(days)
    flag = np.zeros((len(days), len(names)), bool)
    for s, dy, mn in zip(over.symbol, over.day, over["min"]):
        j = np.searchsorted(dn, dy, side="right" if (mn >= 15 * 60 + 30 and dy in di) else "left")
        if j < len(days):
            flag[j, ni[s]] = True
    split = np.array([x <= "2024-12-31" for x in days])[:, None]
    gaps = []
    for lo_, hi_ in ((.0025, .005), (.005, .01), (.01, .02), (.02, .05)):
        row = {"from": lo_, "to": hi_}
        m = (np.abs(g_) >= lo_) & (np.abs(g_) < hi_) & ~flag
        for key, sel in (("train", split), ("check", ~split)):
            row[f"filled_{key}"], row[f"n_{key}"] = num(filled[m & sel].mean(), 3), int((m & sel).sum())
        gaps.append(row)

    # results filings: the first session that could react
    res = ann[ann.group == "results"]
    reactions: dict[str, dict] = {}
    for s, dy, mn in zip(res.symbol, res.day, res["min"]):
        j = np.searchsorted(dn, dy, side="right" if mn >= 15 * 60 + 30 else "left")
        if j >= len(days) or (pd.Timestamp(days[j]) - pd.Timestamp(dy)).days > 5:
            continue
        i = ni[s]
        if not np.isfinite(rng[j, i]):
            continue
        reactions.setdefault(s, {})[days[j]] = {"day": days[j], "gap": num(g_[j, i], 4), "range": num(rng[j, i], 4),
                                                "range_x": num(xday[j, i]), "open_to_close": num(last[j, i] / day_open[j, i] - 1, 4)}
    symbols = {}
    for s, i in ni.items():
        r = sorted(reactions.get(s, {}).values(), key=lambda x: x["day"])
        xs = [x["range_x"] for x in r if x["range_x"] is not None]
        half = [(range(k, k + 6)) for k in range(0, 75, 6)]
        symbols[s] = {"results": r[-8:], "results_range_x": num(np.median(xs) if xs else np.nan), "results_n": len(xs),
                      "usual_day_range": num(np.nanmedian(rng[-250:, i]), 4),
                      # typical 5-minute range and volume by half hour, past 250 sessions
                      "half_hour": [[num(np.nanmedian(R[-250:, list(h)[0]:min(h.stop, 75), i]), 5),
                                     num(np.nanmedian(V[-250:, h.start:min(h.stop, 75), i]), 0)] for h in half]}

    # share of the day's range still to come, by bar
    cone = []
    for k in range(75):
        ahead = (np.nanmax(H[:, k:, :], axis=1) - np.nanmin(L[:, k:, :], axis=1)) / day_open / usual_day
        v = ahead[np.isfinite(ahead)]
        cone.append([num(np.quantile(v, q), 3) for q in (0.2, 0.5, 0.8)])

    # stocks in play at 09:30: do the top five by first-15-minute volume and range stay busy?
    v15, r15, rest = np.nanmean(XV[:, :3, :], axis=1), np.nanmean(XR[:, :3, :], axis=1), np.nanmean(XR[:, 3:, :], axis=1)
    busy = rest >= np.nanquantile(rest, 0.8)
    inplay = {}
    for key, sel in (("train", split[:, 0]), ("check", ~split[:, 0])):
        hits, base = [], []
        for j in np.flatnonzero(sel):
            cand = np.flatnonzero(np.isfinite(v15[j]) & np.isfinite(r15[j]) & np.isfinite(rest[j]))
            if len(cand) >= 40:
                score = np.sqrt(v15[j, cand] * r15[j, cand])
                hits.append(busy[j, cand[np.argsort(-score)[:5]]].mean())
                base.append(busy[j, cand].mean())
        inplay[key] = {"hit": num(np.mean(hits), 3), "chance": num(np.mean(base), 3), "days": len(hits)}

    OUT.write_text(json.dumps({"built_from": days[0], "built_to": days[-1], "names": len(names), "top_tenth_range_x": num(top10),
                               "filing_types": groups, "type_score_auc_2025": auc, "gap_fill": gaps, "cone": cone, "in_play": inplay,
                               "symbols": symbols}, separators=(",", ":"), allow_nan=False))
    print(OUT, OUT.stat().st_size, "auc", auc, json.dumps(groups)[:900], gaps, inplay)


if __name__ == "__main__":
    main()
