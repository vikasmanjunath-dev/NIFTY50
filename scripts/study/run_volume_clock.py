"""Volume clock study at 10:30 (T-172, KR8.2). Rule: docs/INTRADAY_RULE.md section 5. Research set: 58 Nifty 50 names, 2022-01-03 to 2026-11-13.
Dev walk-forward and confirm are scored here; the holdout (2025-11-14 onward) is opened only with --holdout, once, after T-173 is also frozen."""
import glob
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.config import DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.features import volume_clock as vc

WINDOWS = {"dev": ("2023-01-02", "2024-12-31"), "confirm": ("2025-01-02", "2025-11-13"), "holdout": ("2025-11-14", "2026-11-13")}


def main() -> int:
    holdout = "--holdout" in sys.argv[1:]
    bars = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_research" / "interval=5m" / "*.parquet")))], ignore_index=True)
    bars = bars.drop_duplicates(["symbol", "event_time"])
    d = vc.day_table(bars)
    path = PROJECT_ROOT / "reports" / "intraday_volume.json"
    out = json.loads(path.read_text()) if path.exists() else {}
    for name, (start, end) in WINDOWS.items():
        if name == "holdout" and not holdout:
            continue
        if name == "holdout" and "holdout" in out:
            sys.exit("the holdout has already been opened once; its result is in reports/intraday_volume.json")
        p = vc.walk_forward(d, start, end)
        out[name] = vc.score(p)
        r = out[name]
        print(name, f"rows {r['rows']} stocks {r['stocks']} mape cand {r['mape_candidate']:.4f} base {r['mape_baseline']:.4f} gain {r['gain']:.3f} {r['gain_ci95']} cover80 {r['coverage80']:.3f} | vs cum/share: base {r['mape_scaled_baseline']:.4f} gain {r['gain_vs_scaled']:.3f} {[round(x, 3) for x in r['gain_vs_scaled_ci95']]}")
    out["note"] = "58 Nifty 50 names only: one segment (large). Candidate: log-linear on cum and ADV20; baseline B: cum + ADV20 x (1 - static 10:30 share); baseline B2: cum / static share."
    path.write_text(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
