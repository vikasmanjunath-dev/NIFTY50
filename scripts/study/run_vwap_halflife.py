"""Descriptive study: how fast does close minus session VWAP revert, by time bucket and segment (T-176, KR8.4).
Rule: docs/INTRADAY_RULE.md. The Yahoo store holds 60 sessions, so this is context (class E0-E2 at most), never a signal. Writes reports/vwap_halflife.json."""
import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data import intraday_tags as tg, instrument_master as im
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.features.intraday_vwap import session_vwap

BUCKETS = [("09:15-10:00", "09:15", "10:00"), ("10:00-11:30", "10:00", "11:30"), ("11:30-13:30", "11:30", "13:30"),
           ("13:30-15:00", "13:30", "15:00"), ("15:00-15:30", "15:00", "15:30")]
REPS = 200


def phi_of(dev: np.ndarray, prev: np.ndarray) -> float:
    zc = prev - prev.mean()
    d = float((zc ** 2).sum())
    return float((zc * (dev - dev.mean())).sum() / d) if d > 0 else float("nan")


def half_life(phi: float) -> float:
    return float(-np.log(2) / np.log(phi)) if 0 < phi < 1 else float("nan")


def main() -> int:
    bars = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_bars" / "interval=5m" / "*.parquet")))], ignore_index=True)
    bars = bars.drop_duplicates(["symbol", "event_time"]).sort_values(["symbol", "event_time"]).reset_index(drop=True)
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    bars["day"], bars["slot"] = t.dt.strftime("%Y-%m-%d"), t.dt.strftime("%H:%M")
    bars["vwap"] = session_vwap(bars)
    bars["dev"] = (bars.close - bars.vwap) / bars.vwap
    bars["prev"] = bars.groupby(["symbol", "day"]).dev.shift()
    b = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "turnover_lacs"])
    seg = tg.tags(DATA_RAW_DIR / "index_lists", b, set(im.CURRENT_SYMBOLS)).set_index("symbol").segment
    bars["segment"] = bars.symbol.map(seg)
    bars = bars.dropna(subset=["dev", "prev", "segment"])
    days = np.array(sorted(bars.day.unique()))
    rng = np.random.default_rng(0)
    out = {"sessions": int(len(days)), "bar": "5m", "bootstrap": f"{REPS} day resamples, seed 0", "cells": {}}
    for name, lo, hi in BUCKETS:
        for segment in ("large", "mid", "small"):
            c = bars[(bars.slot >= lo) & (bars.slot < hi) & (bars.segment == segment)]
            if len(c) < 1000:
                continue
            by_day = {d: (g.dev.to_numpy(), g.prev.to_numpy()) for d, g in c.groupby("day")}
            phi = phi_of(c.dev.to_numpy(), c.prev.to_numpy())
            boots = []
            for _ in range(REPS):
                pick = [by_day[d] for d in rng.choice(list(by_day), len(by_day))]
                boots.append(half_life(phi_of(np.concatenate([p[0] for p in pick]), np.concatenate([p[1] for p in pick]))))
            lo_ci, hi_ci = np.nanpercentile(boots, [2.5, 97.5])
            out["cells"][f"{name}|{segment}"] = {"pairs": int(len(c)), "stocks": int(c.symbol.nunique()), "phi": round(phi, 4),
                                                 "half_life_bars": round(half_life(phi), 2), "ci95": [round(float(lo_ci), 2), round(float(hi_ci), 2)]}
    (PROJECT_ROOT / "reports" / "vwap_halflife.json").write_text(json.dumps(out, indent=1))
    for k, v in out["cells"].items():
        print(k, v["half_life_bars"], v["ci95"], v["pairs"])
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
