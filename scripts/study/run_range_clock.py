"""Remaining-range quantiles at 10:30, 11:30 and 13:00 (T-173, KR8.3). Rule: docs/INTRADAY_RULE.md section 5. Research set, 58 Nifty 50 names.
Dev walk-forward and confirm are scored here; the holdout (2025-11-14 on) only with --holdout, once, together with T-172."""
import glob
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.features import range_clock as rc

WINDOWS = {"dev": ("2023-01-02", "2024-12-31"), "confirm": ("2025-01-02", "2025-11-13"), "holdout": ("2025-11-14", "2026-11-13")}


def main() -> int:
    holdout = "--holdout" in sys.argv[1:]
    bars = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_research" / "interval=5m" / "*.parquet")))], ignore_index=True)
    bars = bars.drop_duplicates(["symbol", "event_time"])
    path = PROJECT_ROOT / "reports" / "intraday_range.json"
    out = json.loads(path.read_text()) if path.exists() else {}
    for cut in rc.CUTS:
        d = rc.day_table(bars, cut)
        for name, (start, end) in WINDOWS.items():
            if name == "holdout" and not holdout:
                continue
            if name == "holdout" and any(k.startswith("holdout") for k in out):
                sys.exit("the holdout has already been opened once; its result is in reports/intraday_range.json")
            r = rc.score(rc.walk_forward(d, start, end))
            out[f"{name}|{cut}"] = r
            print(name, cut, f"rows {r['rows']} pinball cand {r['pinball_candidate']:.5f} atr {r['pinball_atr']:.5f} ewma {r['pinball_ewma']:.5f} gain {r['gain']:.3f} {[round(x, 3) for x in r['gain_ci95']]} cover80 {r['coverage80']:.3f}", flush=True)
    out["note"] = "58 Nifty 50 names only (one segment). Gain is against the better of time-profile x ATR and EWMA, mean pinball over tau 0.1, 0.5, 0.9."
    path.write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
