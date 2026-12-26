"""T-177 volume spike and absorption versus next-bar range expansion on the Yahoo 5m store. Procedure: docs/INTRADAY_RULE.md section 14 (committed first;
it replaces the earlier unrun draft of this script). Writes reports/intraday_spikes.json. Run: python3 scripts/study/run_spike_study.py"""
import glob
import json
import sys
import time
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import instrument_master as im, intraday_tags as tg
from nifty_analyser.eval import intraday_pattern_grid as pg, intraday_spike_study as ss

T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:4.0f}s] {m}", flush=True)


def main():
    m5, counts = pg.clean(pd.concat((pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data/raw/intraday_bars/interval=5m/*.parquet")))), ignore_index=True))
    full = pd.read_parquet(root / "data/processed/bars500.parquet")
    t = tg.tags(DATA_RAW_DIR / "index_lists", full, set(im.CURRENT_SYMBOLS)).set_index("symbol")["group"]
    seg = t.map({"nifty50": "nifty50", "midcap150": "midcap150"}).fillna("other").to_dict()
    tab = ss.spike_table(m5, seg)
    log(f"rows {len(tab)}, sessions {tab.d.nunique()}, names {tab.symbol.nunique()}, flags {({g: int(tab[g].sum()) for g in ss.GROUPS})}")
    cells, meta = ss.grid(tab)
    log(f"grid {({k: v for k, v in meta.items() if k != 'pooled'})}; classes {pd.Series([c['class'] for c in cells]).value_counts().to_dict()}")
    for r in meta["pooled"]:
        log(f"pooled {r['group']:10s} n={r['n']} stocks={r['stocks']} mean excess {r.get('mean_excess_log', float('nan')):.3f} {[round(x, 3) for x in r.get('ci95', [])]} ratio median {r['ratio_median']:.2f} share>1 {r['ratio_share_above_1']:.2f} 3-bar excess {r['y3_mean_excess']:.3f}")
    for c in sorted((c for c in cells if c['class'] == 'E2'), key=lambda c: c['p']):
        log(f"E2 {c['group']} {c['bucket']} {c['segment']} n={c['n']} excess {c['mean_excess_log']:.3f} {[round(x, 3) for x in c['ci95']]} p={c['p']:.4f}")
    ctl = ss.own_range_control(tab)
    log(f"post-hoc, own-range control: {({g: (round(v['mean_excess_log'], 3), [round(x, 3) for x in v['ci95']]) for g, v in ctl.items()})}")
    strict = {}
    for z in (6.0, 10.0):                                    # post-hoc: the rule's z >= 3 flags about 14% of bars, which is not rare
        tz = ss.spike_table(m5, seg, z=z)
        strict[str(z)] = {g: {k: v for k, v in ss._row(tz, tz[g].to_numpy(bool), {}, 0, 1000).items() if k != "p"} for g in ss.GROUPS}
        strict[str(z)]["own_range_control"] = ss.own_range_control(tz)
        log(f"post-hoc z>={z}: flag rate {tz.spike.mean():.4f}; " + "; ".join(f"{g} n={strict[str(z)][g]['n']} excess {strict[str(z)][g].get('mean_excess_log', float('nan')):.3f}, own-range-controlled {strict[str(z)]['own_range_control'][g]['mean_excess_log']:.3f} {[round(x, 3) for x in strict[str(z)]['own_range_control'][g]['ci95']]}" for g in ss.GROUPS))
    out = {"task": "T-177", "rule": "docs/INTRADAY_RULE.md sections 5 and 14", "store": {"sessions": int(tab.d.nunique()), "names": int(tab.symbol.nunique()), "cleaning": counts},
           "windows": "one window; no confirm or holdout, best class E2, nothing adopted", "grid": {"meta": {k: v for k, v in meta.items() if k != "pooled"}, "cells": cells}, "pooled": meta["pooled"], "post_hoc": {"own_range_control": ctl, "stricter_thresholds": strict},
           "note": "outcome = ln(next-bar range / the stock's median range for that slot); excess against non-spike bars of the same slot and segment; descriptive, not a signal"}
    (root / "reports" / "intraday_spikes.json").write_text(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
