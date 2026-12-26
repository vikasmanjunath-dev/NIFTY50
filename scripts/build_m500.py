"""Daily-move measures for the Nifty 500 pages: last 130 days of every index stock plus segment breadth (T-144 to T-146)."""
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR
from nifty_analyser.data.bhav500 import load  # noqa: F401  (documents the source)
from nifty_analyser.features.daily_move import breadth, measures

KEEP = ["symbol", "segment", "sector", "event_time", "open", "high", "low", "close", "volume", "trades", "delivery_pct", "in_universe", "limit_day",
        "suspect", "ret", "market_part", "sector_part", "own_part", "gap", "intraday", "surprise", "rel_volume", "rel_trades", "close_vs_vwap",
        "delivery_vs_usual", "dist_52w_high", "dist_52w_low"]


def main() -> int:
    t0 = time.time()
    bars = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet")
    m = measures(bars)
    last = sorted(m.event_time.unique())[-130:]
    out = m[m.event_time.isin(last) & m.segment.notna()][KEEP]
    br = breadth(m)
    br = br[br.event_time >= sorted(m.event_time.unique())[-260]]
    for name, frame in (("m500_days", out), ("m500_breadth", br)):
        tmp = DATA_PROCESSED_DIR / f"{name}.tmp"
        frame.to_parquet(tmp, index=False)
        tmp.replace(DATA_PROCESSED_DIR / f"{name}.parquet")
    print(f"{len(out)} rows, {out.symbol.nunique()} stocks, latest {out.event_time.max().date()}, {time.time() - t0:.0f}s")
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
