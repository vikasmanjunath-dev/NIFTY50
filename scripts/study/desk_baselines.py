"""Per-stock blocks the desk shows: past results-day reactions (A11, A17) and the usual day and half hour (B4, D6).

Descriptive history, not a study. Reads 5-minute bars and filings from 2022-01-03 to 2025-11-13 only; the holdout is never read.
Type-level base rates are not computed here: they come from reports/catalogue_tables.json (docs/CATALOGUE_RULE.md).
    python3 scripts/study/desk_baselines.py"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT)]
from nifty_analyser.data.intraday_bars import action_factors  # noqa: E402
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
    day_open = O[:, 0, :]
    last = pd.DataFrame(C.transpose(0, 2, 1).reshape(len(days) * len(names), 75)).ffill(axis=1).iloc[:, -1].to_numpy().reshape(len(days), len(names))
    prev = np.vstack([np.full((1, len(names)), np.nan), last[:-1]])
    dn = np.array(days)
    for _, f in action_factors(ROOT / "data/raw/corporate_actions.json").iterrows():      # splits, bonuses and dividends are not gaps
        s, ex = str(f.symbol).split(":")[-1], pd.Timestamp(f.ex_date).strftime("%Y-%m-%d")
        j = int(np.searchsorted(dn, ex))
        if s in ni and 0 < j < len(days) and ex >= days[0]:
            prev[j, ni[s]] *= f.factor
    gap = day_open / prev - 1
    rng = (np.nanmax(H, axis=1) - np.nanmin(L, axis=1)) / day_open
    usual_day = pd.DataFrame(rng).rolling(60, min_periods=20).median().shift(1).to_numpy()
    xday = rng / usual_day

    ann = pd.read_parquet(ROOT / "data/raw/announcements_nifty50.parquet", columns=["instrument_id", "available_time", "category"])
    t = ann.available_time.dt.tz_convert("Asia/Kolkata")
    ann["day"], ann["min"] = t.dt.strftime("%Y-%m-%d"), t.dt.hour * 60 + t.dt.minute
    ann = ann[(ann.day >= "2022-01-01") & (ann.day <= END) & ann.category.str.contains("(?i)financial result|outcome of board", na=False)]
    raw = ann.instrument_id.str.split(":").str[-1]
    ann = ann.assign(symbol=[r if r in ni else current_symbol(i) for r, i in zip(raw, ann.instrument_id)]).sort_values("available_time")

    reactions: dict[str, dict] = {}
    for s, dy, mn in zip(ann.symbol, ann.day, ann["min"]):
        if s not in ni:
            continue
        late = mn >= 15 * 60          # too late to show in the same session
        j = np.searchsorted(dn, dy, side="right" if late else "left")
        if j >= len(days) or (pd.Timestamp(days[j]) - pd.Timestamp(dy)).days > 5:
            continue
        i = ni[s]
        mine = reactions.setdefault(s, {})
        if not np.isfinite(rng[j, i]) or any(abs((pd.Timestamp(days[j]) - pd.Timestamp(k)).days) < 20 for k in mine):
            continue                  # one per quarter: a restatement is not a second result
        mine[days[j]] = {"day": days[j], "filed": f"{dy} {mn // 60:02d}:{mn % 60:02d}", "gap": num(gap[j, i], 4), "range": num(rng[j, i], 4),
                         "range_x": num(xday[j, i]), "open_to_close": num(last[j, i] / day_open[j, i] - 1, 4)}

    R = (H - L) / O
    symbols = {}
    for s, i in ni.items():
        r = sorted(reactions.get(s, {}).values(), key=lambda x: x["day"])
        xs = [x["range_x"] for x in r[-8:] if x["range_x"] is not None]
        symbols[s] = {"results": r[-8:], "results_range_x": num(np.median(xs) if xs else np.nan), "results_n": len(xs),
                      "usual_day_range": num(np.nanmedian(rng[-60:, i]), 4),
                      "half_hour": [[num(np.nanmedian(R[-250:, k:k + 6, i]), 5), num(np.nanmedian(V[-250:, k:k + 6, i]), 0)] for k in range(0, 75, 6)]}

    OUT.write_text(json.dumps({"built_from": days[0], "built_to": days[-1], "symbols": symbols}, separators=(",", ":"), allow_nan=False))
    print(OUT, OUT.stat().st_size, len(symbols))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
