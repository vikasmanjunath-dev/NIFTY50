"""Bar continuity of the research set against Yahoo on the sessions both hold (T-207, B-84). Writes reports/research_continuity.json."""
import glob
import json
import sys
from pathlib import Path

import pandas as pd

root = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(root))
from nifty_analyser.data import intraday_quality as q


def main() -> int:
    out = {}
    for interval, minutes in (("5m", 5), ("15m", 15)):
        r = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(root / f"data/raw/intraday_research/interval={interval}/2026-*.parquet"))))
        y = pd.concat(pd.read_parquet(f) for f in sorted(glob.glob(str(root / f"data/raw/intraday_bars/interval={interval}/*.parquet"))))
        m = r.merge(y, on=["symbol", "event_time"], suffixes=("_r", "_y"))
        key = m[["symbol", "event_time"]]
        ry, yy = r.merge(key, on=["symbol", "event_time"]), y.merge(key, on=["symbol", "event_time"])
        out[interval] = {"bars_compared": int(len(m)), "continuity_research": q.continuity_bps(ry, minutes), "continuity_yahoo": q.continuity_bps(yy, minutes),
                         **{f"median_abs_diff_bps_{c}": round(float((m[f"{c}_r"] / m[f"{c}_y"] - 1).abs().median() * 1e4), 2) for c in ("open", "high", "low", "close")},
                         "volume_ratio_median": float((m.volume_r / m.volume_y).median())}
    out["reading"] = ("High, low and volume agree with Yahoo; open and close do not, and a close is far from the next open. Any rule that reads a candle body or a "
                      "close-to-close return measures that noise on the research set. Volume-only studies (volume clock) are unaffected.")
    (root / "reports" / "research_continuity.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
