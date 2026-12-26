"""T-175 opening range and gap study on the Yahoo 5m store. Procedure: docs/INTRADAY_RULE.md section 12 (committed first).
Writes reports/intraday_opening.json. Run: python3 scripts/study/run_opening_study.py"""
import glob
import json
import sys
import time
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import instrument_master as im, intraday_tags as tg
from nifty_analyser.eval import intraday_opening_study as st, intraday_pattern_grid as g, lookahead
from nifty_analyser.features import intraday_opening as op

T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:4.0f}s] {m}", flush=True)


def main():
    m5, counts = g.clean(pd.concat((pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data/raw/intraday_bars/interval=5m/*.parquet")))), ignore_index=True))
    full = pd.read_parquet(root / "data/processed/bars500.parquet")
    daily = full[["symbol", "event_time", "high", "low", "close", "prev_close"]]
    t = tg.tags(DATA_RAW_DIR / "index_lists", full, set(im.CURRENT_SYMBOLS)).set_index("symbol")["group"]
    seg = t.map({"nifty50": "nifty50", "midcap150": "midcap150"}).fillna("other").to_dict()
    sub = m5[m5.symbol.isin(sorted(m5.symbol.unique())[:20])].reset_index(drop=True)
    la = lookahead.truncation_check(lambda b: pd.concat([b[["symbol", "event_time"]], op.events(b, daily)[0].astype(float)], axis=1), sub, cuts=6)
    log(f"look-ahead truncation check on events: {la['rows_compared']} rows compared, {la['mismatches']} mismatches")
    if not la["ok"]:
        raise SystemExit(f"look-ahead leak: {la['first_mismatch']}")
    flags, sess = op.events(m5, daily)
    log(f"events: {int(flags.to_numpy().sum())} flags over {len(sess)} stock-sessions; per flag {flags.sum().to_dict()}")
    cost = g.cost_fractions(m5, full[["symbol", "event_time", "close", "ret", "turnover_lacs"]])
    prep = g.prepare(m5, 5, seg)
    cells, meta = g.grid(prep, flags, cost, "5m", log=None)
    log(f"grid {meta}")
    desc = st.describe(sess, seg)
    log(f"OR15 shares {({k: round(v['rate'], 3) for k, v in desc['or']['OR15']['share'].items()})}; gap rows {[(r['bucket_atr'], r['n'], round(r['rate'], 3) if r['n'] else None) for r in desc['gap']]}")
    e2 = [c for c in cells if c["class"] == "E2"]
    for c in sorted(e2, key=lambda c: c["p"]):
        log(f"E2 {c['pattern']} {c['bucket']} {c['segment']} n={c['n']} stocks={c['stocks']} excess {c['excess_bps']:.1f}bps favoured {c['favoured']} net {({s: [round(x, 1) for x in c[f'net_{s}_bps']] for s in ('long', 'short')})}")
    out = {"rule": "docs/INTRADAY_RULE.md sections 5, 9 and 12", "store": {"sessions": int(sess.day.nunique()), "names": int(sess.symbol.nunique()), "cleaning": counts},
           "lookahead": {k: la[k] for k in ("cuts", "rows_compared", "mismatches")}, "cost_bps": {"median": float(cost.median() * 1e4)},
           "windows": "one window, no confirm or holdout, best class E2, nothing adopted", "grid": {"meta": meta, "classes": pd.Series([c["class"] for c in cells]).value_counts().to_dict(), "cells": cells}, "describe": desc}
    (root / "reports/intraday_opening.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
