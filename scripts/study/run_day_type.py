"""T-174 day type and intraday HAR-RV on the Yahoo 5m store. Procedure: docs/INTRADAY_RULE.md section 13 (committed first).
Writes reports/intraday_day_type.json. Run: python3 scripts/study/run_day_type.py"""
import glob
import json
import sys
import time
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import instrument_master as im, intraday_tags as tg
from nifty_analyser.eval import intraday_day_type as dt, intraday_pattern_grid as g

T0 = time.time()


def log(m):
    print(f"[{time.time() - T0:4.0f}s] {m}", flush=True)


def main():
    m5, counts = g.clean(pd.concat((pd.read_parquet(f) for f in sorted(glob.glob(str(root / "data/raw/intraday_bars/interval=5m/*.parquet")))), ignore_index=True))
    full = pd.read_parquet(root / "data/processed/bars500.parquet")
    t = tg.tags(DATA_RAW_DIR / "index_lists", full, set(im.CURRENT_SYMBOLS)).set_index("symbol")["group"]
    seg = t.map({"nifty50": "nifty50", "midcap150": "midcap150"}).fillna("other").to_dict()
    tab = dt.day_table(m5, full[["symbol", "event_time", "high", "low", "close", "prev_close"]], seg)
    log(f"rows {len(tab)}, sessions {tab.day.nunique()}, names {tab.symbol.nunique()}, class share {tab.label.value_counts(normalize=True).round(3).to_dict()}")
    wf = dt.walk_forward(tab)
    ev = dt.evaluate(wf)
    # post-hoc diagnostic, not part of the pass line: reversal needs |m| >= 0.25 ATR by definition, so the model gets that part for free; split on it
    diag = {}
    for name, sub in (("opening_move_under_0.25_ATR", wf[wf.abs_m < 0.25]), ("opening_move_at_least_0.25_ATR", wf[wf.abs_m >= 0.25])):
        e = dt.evaluate(sub)
        pc = next(c for c in e["cells"] if c["segment"] == "all")
        diag[name] = {"n": pc["n"], "class_share": e["class_share"], "brier": pc["brier"], "brier_gain": pc["brier_gain"], "auc_lgbm": {k: v["auc"] for k, v in pc["auc"]["pl"].items()}}
        log(f"diag {name}: n={pc['n']} share {({k: round(v, 3) for k, v in e['class_share'].items()})} gain lgbm {pc['brier_gain']['pl']['gain']:.3f} {[round(x, 3) for x in pc['brier_gain']['pl']['ci95']]} logit {pc['brier_gain']['pg']['gain']:.3f} AUC {({k: round(v, 3) for k, v in diag[name]['auc_lgbm'].items()})}")
    log(f"pass_dev_line {ev['pass_dev_line']}; test class share {ev['class_share']}")
    for c in ev["cells"]:
        log(f"{c['segment']:9s} n={c['n']:6d} brier {({k: round(v, 4) for k, v in c['brier'].items()})} gain lgbm {c['brier_gain']['pl']['gain']:.3f} {[round(x, 3) for x in c['brier_gain']['pl']['ci95']]} logit {c['brier_gain']['pg']['gain']:.3f} {[round(x, 3) for x in c['brier_gain']['pg']['ci95']]}")
        log(f"   AUC lgbm {({k: round(v['auc'], 3) for k, v in c['auc']['pl'].items()})} logit {({k: round(v['auc'], 3) for k, v in c['auc']['pg'].items()})}; HAR mse {c['har']['mse_candidate']:.4f} vs {c['har']['mse_baseline']:.4f} gain {c['har']['gain']['gain']:.3f} {[round(x, 3) for x in c['har']['gain']['ci95']]}")
    out = {"rule": "docs/INTRADAY_RULE.md sections 5 and 13", "store": {"sessions": int(tab.day.nunique()), "names": int(tab.symbol.nunique()), "cleaning": counts},
           "windows": "one window, walk-forward from the 31st session; no confirm or holdout, nothing adopted", "diagnostic_post_hoc": diag, **ev}
    (root / "reports/intraday_day_type.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
