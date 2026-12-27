"""Keep your own record of 1-minute bars and when each one arrived. Off unless you run it with --run; nothing schedules it.

There is no broker or tick feed, so this asks the same unofficial source the app already uses (Yahoo, personal use, D-014) for a few
stocks you name, and appends bars not stored before to data/processed/recorder/<date>.parquet with a `received` column.

  python3 scripts/record_bars.py --run --symbols INFY,TCS --minutes 60
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from nifty_analyser.config import DATA_PROCESSED_DIR  # noqa: E402
from nifty_analyser.data.timestamps import write_parquet_atomic  # noqa: E402

MOST, EVERY, IST = 20, 60, "Asia/Kolkata"


def add(root: Path, bars: pd.DataFrame, received: pd.Timestamp) -> int:
    """Append completed bars not stored yet; a stored bar keeps the time it was first seen."""
    bars = bars[bars.event_time + pd.Timedelta(minutes=1) <= received].assign(received=received)
    added = 0
    for day, part in bars.groupby(bars.event_time.dt.strftime("%Y-%m-%d")):
        path = root / f"{day}.parquet"
        old = pd.read_parquet(path) if path.exists() else part.iloc[:0]
        merged = pd.concat([old, part], ignore_index=True).drop_duplicates(["symbol", "event_time"], keep="first")
        if len(merged) > len(old):
            path.parent.mkdir(parents=True, exist_ok=True)
            write_parquet_atomic(merged.sort_values(["symbol", "event_time"]), path)
            added += len(merged) - len(old)
    return added


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--run", action="store_true", help="actually fetch; without it nothing happens")
    p.add_argument("--symbols", default="", help=f"comma separated, at most {MOST}")
    p.add_argument("--minutes", type=float, default=60)
    a = p.parse_args(argv)
    names = [s.strip().upper() for s in a.symbols.split(",") if s.strip()]
    if not a.run or not 0 < len(names) <= MOST:
        print(f"Off. Run with --run --symbols A,B (1 to {MOST} names) to record.")
        return 0 if not a.run else 2
    from fetch_intraday_yahoo import clean, download

    root, end = DATA_PROCESSED_DIR / "recorder", time.monotonic() + a.minutes * 60
    while time.monotonic() < end:
        try:
            n = add(root, clean(download(names, "1m", "1d", pause=0)), pd.Timestamp.now(tz=IST))
            print(f"{pd.Timestamp.now(tz=IST):%H:%M:%S} {n} new bars")
        except Exception as exc:          # the source is unofficial and fails in many ways; say so and try again next minute
            print(f"fetch failed: {exc}")
        time.sleep(EVERY)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
