"""Run the intraday data-quality checks on the stored bars and measure KR8.1 (T-164). Writes reports/intraday_quality.json."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data import intraday_quality as q


def main() -> int:
    out = {}
    for interval in ("5m", "15m"):
        files = sorted((DATA_RAW_DIR / "intraday_bars" / f"interval={interval}").glob("*.parquet"))
        if not files:
            continue
        bars = pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)
        out[interval] = {**q.report(bars, interval), "first": str(bars.event_time.min()), "last": str(bars.event_time.max()),
                         "names": int(bars.symbol.nunique())}
        if interval == "5m":
            out["kr8_1"] = q.kr81(bars)
    (PROJECT_ROOT / "reports" / "intraday_quality.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
