"""T-207: pattern grid on the research set with fit, confirm and holdout. Procedure: docs/INTRADAY_RULE.md section 10 (committed first).
Stages (each runs in one sitting, cached under STUDY_CACHE):  prep | fit 5m | fit 15m | confirm | holdout (once, refuses a second run).
Writes reports/pattern_research.json after confirm and adds the holdout to it. Run: python3 scripts/study/run_pattern_research.py prep ; fit 5m ; fit 15m ; confirm ; holdout"""
import glob
import json
import os
import sys
import time
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(root))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data import instrument_master as im, intraday_tags as tg
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.eval import intraday_pattern_grid as g, intraday_pattern_research as rs, lookahead
from nifty_analyser.features.intraday_patterns import detect

T0 = time.time()
CACHE = Path(os.environ.get("STUDY_CACHE", root / "data/processed/_pattern_research_cache"))
if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    CACHE.mkdir(parents=True, exist_ok=True)
    REPORT, MARKER = root / "reports/pattern_research.json", root / "reports/pattern_research_holdout.opened"
    TF = (("5m", 5), ("15m", 15))


    def log(msg):
        print(f"[{time.time() - T0:5.0f}s] {msg}", flush=True)


    def load(interval):
        return pd.concat((pd.read_parquet(f) for f in sorted(glob.glob(str(root / f"data/raw/intraday_research/interval={interval}/*.parquet")))), ignore_index=True)


    def session_only(b):
        t = pd.to_datetime(b.event_time).dt.tz_convert(IST).dt.strftime("%H:%M")
        return b[(t >= "09:15") & (t < "15:30")]           # the Muhurat evenings are not regular sessions


    def stage_prep():
        meta = {"filters": {}, "windows": {}}
        daily = pd.read_parquet(root / "data/processed/bars500.parquet")
        t = tg.tags(DATA_RAW_DIR / "index_lists", daily, set(im.CURRENT_SYMBOLS)).set_index("symbol")["group"]
        seg = t.map({"nifty50": "nifty50", "midcap150": "midcap150"}).fillna("other").to_dict()
        meta["segments"] = pd.Series({s: seg.get(s, "other") for s in load("5m").symbol.unique()}).value_counts().to_dict()
        bars = {}
        for tf, minutes in TF:
            b = session_only(load(tf)); n0 = len(b)
            b, counts = g.clean(b)
            b, split = rs.drop_split_days(b)
            bars[tf] = b.reset_index(drop=True)
            meta["filters"][tf] = {"in_session": n0, "cleaning": counts, "split_days": split, "kept": int(len(bars[tf]))}
            log(f"{tf}: {meta['filters'][tf]}")
        days = pd.to_datetime(bars["5m"].event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
        win = rs.window_days(days.unique())
        meta["windows"] = {k: {"sessions": len(v), "first": min(v), "last": max(v)} for k, v in win.items()}
        log(f"windows {meta['windows']}")
        fit5 = bars["5m"][days.isin(win["fit"]).to_numpy()]
        cost = g.cost_fractions(fit5, daily[["symbol", "event_time", "close", "ret", "turnover_lacs"]])    # per-stock level from the fit window only
        cost.to_frame("cost").to_parquet(CACHE / "cost.parquet")
        meta["cost_bps"] = {"median": float(cost.median() * 1e4), "p10": float(cost.quantile(.1) * 1e4), "p90": float(cost.quantile(.9) * 1e4)}
        sub = fit5[fit5.symbol.isin(sorted(fit5.symbol.unique())[:12])].reset_index(drop=True)
        la = lookahead.truncation_check(lambda b: pd.concat([b[["symbol", "event_time"]], detect(b).astype(float)], axis=1), sub, cuts=6)
        meta["lookahead"] = {k: la[k] for k in ("cuts", "rows_compared", "mismatches")}
        log(f"look-ahead: {meta['lookahead']}")
        if not la["ok"]:
            raise SystemExit("look-ahead leak: the grid does not run")
        for tf, minutes in TF:                                   # each window is prepared on its own bars: no tercile or ATR sees another window
            d = pd.to_datetime(bars[tf].event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
            for w, ds in win.items():
                bw = bars[tf][d.isin(ds).to_numpy()].reset_index(drop=True)
                prep, flags = g.prepare(bw, minutes, seg), detect(bw)
                prep.to_parquet(CACHE / f"prep_{tf}_{w}.parquet"); flags.to_parquet(CACHE / f"flags_{tf}_{w}.parquet")
                meta.setdefault("usable_bars", {})[f"{tf}_{w}"] = int(prep.usable.sum())
                log(f"{tf} {w}: {int(prep.usable.sum())} usable bars")
        (CACHE / "meta.json").write_text(json.dumps(meta))


    def stage_fit(tf):
        prep, flags = pd.read_parquet(CACHE / f"prep_{tf}_fit.parquet"), pd.read_parquet(CACHE / f"flags_{tf}_fit.parquet")
        cost = pd.read_parquet(CACHE / "cost.parquet")["cost"]
        cells, meta = g.grid(prep, flags, cost, tf, log=log)
        (CACHE / f"fit_{tf}.json").write_text(json.dumps({"cells": cells, "meta": meta}))
        log(f"{tf} fit: {meta}")


    def _stage(tf, w, cell, cost):
        prep, flags = pd.read_parquet(CACHE / f"prep_{tf}_{w}.parquet"), pd.read_parquet(CACHE / f"flags_{tf}_{w}.parquet")
        return rs.net_test(prep, flags, cost, cell, set(prep.day))


    def stage_confirm():
        cost = pd.read_parquet(CACHE / "cost.parquet")["cost"]
        cells, fit_meta, disc = [], {}, []
        for tf, _ in TF:
            fr = json.loads((CACHE / f"fit_{tf}.json").read_text()); cells += fr["cells"]; fit_meta[tf] = fr["meta"]
        disc = [c for c in cells if c["class"] == "E2"]
        log(f"fit discoveries: {len(disc)}")
        for c in disc:
            c["confirm"] = _stage(c["timeframe"], "confirm", c, cost)
        if disc:
            ok = rs.holm([c["confirm"]["p_one_sided"] for c in disc])
            for c, h in zip(disc, ok):
                k = c["confirm"]
                k["holm_pass"], k["passed"] = bool(h), bool(h and k["eligible"] and k["net_mean_bps"] is not None and k["net_mean_bps"] > 0 and k["ci95_bps"][0] > 0)
        meta = json.loads((CACHE / "meta.json").read_text())
        rep = {"rule": "docs/INTRADAY_RULE.md section 10", "meta": meta, "fit_meta": fit_meta, "cells": cells, "fit_discoveries": len(disc),
               "confirm_passed": sum(1 for c in disc if c["confirm"]["passed"]), "holdout": "not opened"}
        REPORT.write_text(json.dumps(rep, indent=1))
        log(f"confirm: {rep['confirm_passed']} of {len(disc)} pass")
        for c in disc:
            log(f"  {c['timeframe']} {c['pattern']} {c['bucket']} {c['segment']} {c['favoured']} fit excess={c['excess_bps']:.1f}bps | confirm n={c['confirm']['n']} net={c['confirm']['net_mean_bps']} ci={c['confirm']['ci95_bps']} passed={c['confirm'].get('passed')}")


    def stage_holdout():
        if MARKER.exists():
            raise SystemExit("The holdout was already opened once; it is not re-run (rule section 10).")
        rep = json.loads(REPORT.read_text())
        if rep["holdout"] != "not opened":
            raise SystemExit("report says the holdout was opened")
        cost = pd.read_parquet(CACHE / "cost.parquet")["cost"]
        MARKER.write_text(f"opened {pd.Timestamp.now(tz=IST).isoformat()}\n")        # written first: a crash must not allow a second look
        passed = [c for c in rep["cells"] if c.get("confirm", {}).get("passed")]
        for c in passed:
            h = _stage(c["timeframe"], "holdout", c, cost)
            h["passed"] = bool(h["eligible"] and h["net_mean_bps"] is not None and h["net_mean_bps"] > 0 and h["ci95_bps"][0] > 0)
            c["holdout"] = h
            c["class"] = "E3" if h["passed"] else "E2"
        rep["holdout"] = {"opened": True, "cells": len(passed), "e3": sum(1 for c in passed if c["class"] == "E3")}
        rep["class_counts"] = pd.Series([c["class"] for c in rep["cells"]]).value_counts().to_dict()
        REPORT.write_text(json.dumps(rep, indent=1))
        log(f"holdout: {rep['holdout']} classes {rep['class_counts']}")


    if __name__ == "__main__":
        a = sys.argv[1:]
        {"prep": stage_prep, "fit": lambda: stage_fit(a[1]), "confirm": stage_confirm, "holdout": stage_holdout}[a[0]]()
