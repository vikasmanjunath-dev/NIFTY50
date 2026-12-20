"""T-173 range clock study on the Yahoo 5m store. Procedure: docs/INTRADAY_RULE.md section 10 (committed first). Writes reports/intraday_range.json.
Run: python3 scripts/run_range_clock.py"""
import glob
import json
import sys
import time
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import instrument_master as im, intraday_tags as tg
from nifty_analyser.eval import intraday_pattern_grid as pg, intraday_range_clock as rc

T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:4.0f}s] {m}", flush=True)


def main():
    m5, counts = pg.clean(pd.concat((pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data/raw/intraday_bars/interval=5m/*.parquet")))), ignore_index=True))
    daily = pd.read_parquet(root / "data/processed/bars500.parquet")
    t = tg.tags(DATA_RAW_DIR / "index_lists", daily, set(im.CURRENT_SYMBOLS)).set_index("symbol")["group"]
    seg = t.map({"nifty50": "nifty50", "midcap150": "midcap150"}).fillna("other").to_dict()
    table = rc.snapshot_table(m5, daily[["symbol", "event_time", "high", "low", "close", "prev_close"]], seg)
    log(f"snapshot rows {len(table)}, sessions {table.day.nunique()}, names {table.symbol.nunique()}")
    ev = rc.evaluate(rc.walk_forward(table))
    log(f"pass_dev_line {ev['pass_dev_line']}")
    for c in ev["cells"]:
        if c["segment"] == "all":
            log(f"{c['snapshot']} n={c['n']} pinball {({k: round(v, 4) for k, v in c['pinball'].items()})} gain_pc {c['gain_pc']['gain']:.3f} {[round(x, 3) for x in c['gain_pc']['ci95']]} gain_pcc {c['gain_pcc']['gain']:.3f} cover {({k: round(v, 3) for k, v in c['coverage_80'].items()})}")
    out = {"rule": "docs/INTRADAY_RULE.md sections 5 and 10", "store": {"sessions": int(table.day.nunique()), "names": int(table.symbol.nunique()), "cleaning": counts},
           "windows": "one window, walk-forward from the 31st session; no confirm or holdout exists, nothing adopted", **ev}
    (root / "reports/intraday_range.json").write_text(json.dumps(out, indent=1))


main()
