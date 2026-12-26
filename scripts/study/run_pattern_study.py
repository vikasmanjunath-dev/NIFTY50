"""T-184 pattern evidence grid and T-187 direction gate on the Yahoo 5m/15m store. Procedure: docs/INTRADAY_RULE.md section 9 (committed first).
Stages cache to a folder so each runs in one sitting:  prep | grid 5m | grid 15m | final.  Writes reports/pattern_evidence.json and
reports/intraday_direction_gate.json (final). Run: python3 scripts/study/run_pattern_study.py prep ; ... grid 5m ; ... grid 15m ; ... final"""
import glob
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import instrument_master as im, intraday_tags as tg
from nifty_analyser.eval import intraday_pattern_grid as g, lookahead
from nifty_analyser.features import intraday_costs as ic
from nifty_analyser.features.intraday_patterns import detect
from nifty_analyser.features.intraday_trend import alignment

T0 = time.time()
CACHE = Path(os.environ.get("STUDY_CACHE", root / "data/processed/_pattern_study_cache"))
if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    CACHE.mkdir(parents=True, exist_ok=True)
    TF = (("5m", 5), ("15m", 15))


    def log(msg):
        print(f"[{time.time() - T0:5.0f}s] {msg}", flush=True)


    def load(interval):
        return pd.concat((pd.read_parquet(f) for f in sorted(glob.glob(str(root / f"data/raw/intraday_bars/interval={interval}/*.parquet")))), ignore_index=True)


    def cleaned():
        (m5, c5), (m15, c15) = g.clean(load("5m")), g.clean(load("15m"))
        return m5, m15, {"5m": c5, "15m": c15}


    def stage_prep():
        m5, m15, counts = cleaned()
        daily = pd.read_parquet(root / "data/processed/bars500.parquet", columns=["symbol", "event_time", "close", "ret", "turnover_lacs"])
        t = tg.tags(DATA_RAW_DIR / "index_lists", pd.read_parquet(root / "data/processed/bars500.parquet"), set(im.CURRENT_SYMBOLS)).set_index("symbol")["group"]
        seg = t.map({"nifty50": "nifty50", "midcap150": "midcap150"}).fillna("other").to_dict()
        cost = g.cost_fractions(m5, daily)
        log(f"cost per round trip, bps: median {cost.median() * 1e4:.1f}, p10 {cost.quantile(.1) * 1e4:.1f}, p90 {cost.quantile(.9) * 1e4:.1f}")
        sub = m5[m5.symbol.isin(sorted(m5.symbol.unique())[:20])].reset_index(drop=True)
        la = lookahead.truncation_check(lambda b: pd.concat([b[["symbol", "event_time"]], detect(b).astype(float)], axis=1), sub, cuts=6)
        log(f"look-ahead truncation check on detect: {la['rows_compared']} rows compared, {la['mismatches']} mismatches")
        if not la["ok"]:
            raise SystemExit(f"look-ahead leak: the grid does not run ({la['first_mismatch']})")
        meta = {"segments": pd.Series(seg).value_counts().to_dict(), "cleaning": counts, "lookahead": {k: la[k] for k in ("cuts", "rows_compared", "mismatches")}, "store": {}}
        for tf, minutes in TF:
            bars = m5 if tf == "5m" else m15
            prep, flags = g.prepare(bars, minutes, seg), detect(bars)
            prep.to_parquet(CACHE / f"prep_{tf}.parquet"); flags.to_parquet(CACHE / f"flags_{tf}.parquet")
            meta["store"][tf] = {"sessions": int(prep.day.nunique()), "names": int(prep.symbol.nunique()), "usable_bars": int(prep.usable.sum())}
            log(f"{tf}: prepared and flagged ({meta['store'][tf]})")
        cost.to_frame("cost").to_parquet(CACHE / "cost.parquet")
        meta["cost"] = {"order_rupees": 100000, "charges_table_as_of": ic.CHARGES[0]["as_of"],
                        "round_trip_bps": {"median": float(cost.median() * 1e4), "p10": float(cost.quantile(.1) * 1e4), "p90": float(cost.quantile(.9) * 1e4)}}
        (CACHE / "meta.json").write_text(json.dumps(meta))


    def stage_grid(tf):
        prep, flags = pd.read_parquet(CACHE / f"prep_{tf}.parquet"), pd.read_parquet(CACHE / f"flags_{tf}.parquet")
        cost = pd.read_parquet(CACHE / "cost.parquet")["cost"]
        cells, meta = g.grid(prep, flags, cost, tf, log=log)
        (CACHE / f"grid_{tf}.json").write_text(json.dumps({"cells": cells, "meta": meta}))
        log(f"{tf}: grid {meta}")


    def stage_final():
        meta = json.loads((CACHE / "meta.json").read_text())
        cost = pd.read_parquet(CACHE / "cost.parquet")["cost"]
        m5, m15, _ = cleaned()
        daily = pd.read_parquet(root / "data/processed/bars500.parquet", columns=["symbol", "event_time", "close"])
        cells, metas, tests = [], {}, []
        for tf, _ in TF:
            gr = json.loads((CACHE / f"grid_{tf}.json").read_text())
            cells += gr["cells"]; metas[tf] = gr["meta"]
            prep, flags = pd.read_parquet(CACHE / f"prep_{tf}.parquet"), pd.read_parquet(CACHE / f"flags_{tf}.parquet")
            u = prep[prep.usable]
            cst = cost.reindex(u.symbol).fillna(cost.median()).to_numpy()
            d1 = g.pattern_direction(flags).loc[u.index].to_numpy()
            tests.append(g.direction_test(f"D1_pattern_{tf}", d1, u.r.to_numpy(), cst, u.dcode.to_numpy(), u.symbol.to_numpy()))
            if tf == "5m":
                a = alignment(m5, 5, {"15m": m15}, daily)
                key = pd.MultiIndex.from_arrays([m5.symbol.loc[u.index], m5.event_time.loc[u.index]])
                score = a.set_index(["symbol", "event_time"])["score"].reindex(key).to_numpy()
                d2 = np.where(score >= 0.75, 1, np.where(score <= -0.75, -1, 0))
                d3 = np.where((d1 == d2) & (d1 != 0), d1, 0)
                for name, d in (("D2_alignment_5m", d2), ("D3_agree_5m", d3)):
                    tests.append(g.direction_test(name, d, u.r.to_numpy(), cst, u.dcode.to_numpy(), u.symbol.to_numpy()))
                log("direction tests on 5m done")
        tests = g.gate(tests)
        classes = pd.Series([c["class"] for c in cells]).value_counts().to_dict()
        ev = {"rule": "docs/INTRADAY_RULE.md section 9", "store": {**meta["store"], "cleaning": meta["cleaning"], "segments": meta["segments"]}, "cost": meta["cost"], "lookahead": meta["lookahead"],
              "meta": metas, "class_counts": classes, "best_class_possible": "E2 (store under 12 months, no confirm or holdout)", "cells_published_equals_cells_tested": len(cells), "cells": cells}
        (root / "reports/pattern_evidence.json").write_text(json.dumps(ev, indent=1))
        gate = {"rule": "docs/INTRADAY_RULE.md sections 6 and 9", "store": meta["store"]["5m"], "k4_history": {"auc": 0.51, "source": "reports/intraday_direction.json"}, "tests": tests,
                "verdict": "no evidence that patterns or timeframe alignment give direction after costs; E3 is unreachable on this store, so nothing renders", "rendered": False}
        (root / "reports/intraday_direction_gate.json").write_text(json.dumps(gate, indent=1))
        log(f"classes {classes}")
        for x in tests:
            log(f"{x['test']}: n={x['n']} class={x['class']} auc={x.get('auc_gross')} ci={x.get('auc_gross_ci95')} net_auc={x.get('auc_net')} win={x.get('net_win_rate')}")
        for c in sorted([c for c in cells if "excess_bps" in c], key=lambda c: c["p"])[:8]:
            log(f"  {c['timeframe']} {c['pattern']} {c['bucket']} {c['segment']} n={c['n']} excess={c['excess_bps']:.1f}bps p={c['p']:.4f} {c['class']} net_fav_ci_above0={c['net_favoured_interval_above_zero']}")


    if __name__ == "__main__":
        {"prep": stage_prep, "grid": lambda: stage_grid(sys.argv[2]), "final": stage_final}[sys.argv[1]]()
