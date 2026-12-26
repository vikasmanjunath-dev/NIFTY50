"""T-185 pattern grid qualified by context, Yahoo 5m store. Procedure: docs/INTRADAY_RULE.md section 15 (committed first).
Recomputes the prepared bars, pattern flags and costs exactly as the prep stage of scripts/study/run_pattern_study.py (the store has grown since the T-184 cache).
Writes reports/pattern_context.json. Run: python3 scripts/study/run_context_study.py"""
import glob
import json
import sys
import time
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import instrument_master as im, intraday_tags as tg
from nifty_analyser.features.intraday_patterns import detect
from nifty_analyser.eval import intraday_context_grid as cg, intraday_pattern_grid as g, lookahead
from nifty_analyser.features import intraday_context as ic

T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:4.0f}s] {m}", flush=True)


def main():
    m5, counts = g.clean(pd.concat((pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data/raw/intraday_bars/interval=5m/*.parquet")))), ignore_index=True))
    full = pd.read_parquet(root / "data/processed/bars500.parquet")
    t = tg.tags(DATA_RAW_DIR / "index_lists", full, set(im.CURRENT_SYMBOLS)).set_index("symbol")["group"]
    seg = t.map({"nifty50": "nifty50", "midcap150": "midcap150"}).fillna("other").to_dict()
    cost = g.cost_fractions(m5, full[["symbol", "event_time", "close", "ret", "turnover_lacs"]])
    prep, flags = g.prepare(m5, 5, seg), detect(m5)
    log(f"prepared {len(prep)} bars, {int(prep.usable.sum())} usable, {prep.day.nunique()} sessions; cost median {cost.median() * 1e4:.1f} bps")
    sub = m5[m5.symbol.isin(sorted(m5.symbol.unique())[:20])].reset_index(drop=True)
    la = lookahead.truncation_check(lambda b: pd.concat([b[["symbol", "event_time"]], ic.context(b).astype(float)], axis=1), sub, cuts=6)
    log(f"look-ahead truncation check on context: {la['rows_compared']} rows compared, {la['mismatches']} mismatches")
    if not la["ok"]:
        raise SystemExit(f"look-ahead leak: {la['first_mismatch']}")
    ctx = ic.context(m5)
    log(f"context share of usable bars: {ctx.reindex(prep.index)[prep.usable].mean().round(4).to_dict()}")
    alone = cg.context_alone(prep, ctx)
    for r in alone:
        log(f"alone {r['context']:10s} bars={r['bars']} excess {r.get('mean_excess_bps', float('nan')):.2f} bps {[round(x, 2) for x in r.get('ci95_bps', [])]}")
    cells, meta = cg.run(prep, flags, ctx, cost, log=None)
    cls = pd.Series([c["class"] for c in cells]).value_counts().to_dict()
    log(f"grid {meta}; classes {cls}")
    for c in sorted((c for c in cells if c["class"] == "E2"), key=lambda c: c["p"]):
        fav = c["favoured"]
        log(f"E2 {c['pattern']} | {c['context']} | {c['bucket']} {c['segment']} n={c['n']} stocks={c['stocks']} excess {c['excess_bps']:.1f} bps favoured {fav} net {[round(x, 1) for x in c[f'net_{fav}_bps']]} above0={c['net_favoured_interval_above_zero']}")
    out = {"rule": "docs/INTRADAY_RULE.md sections 5, 9 and 15", "store": {"sessions": int(prep.day.nunique()), "names": int(prep.symbol.nunique()), "cleaning": counts},
           "lookahead": {k: la[k] for k in ("cuts", "rows_compared", "mismatches")}, "windows": "one window, no confirm or holdout, best class E2, nothing adopted",
           "context_alone": alone, "grid": {"meta": meta, "classes": cls, "cells": cells}}
    (root / "reports/pattern_context.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
