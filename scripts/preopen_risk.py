"""Run before 09:00 IST: fetch the last US session and write data/processed/preopen.json for the Pre-open page."""
import json
import os
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from backfill_global import fetch

from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.data.index_membership import instrument_ids_as_of
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.data.timestamps import drop_unfinished
from nifty_analyser.features.volatility_global import stamp
from nifty_analyser.ops import disk
from nifty_analyser.ops.notify import notify
from nifty_analyser.ops.preopen import build, gap_history, keep_awake, retry
from nifty_analyser.ops.vol_forecast import load_meetings


def main():
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    if now.weekday() >= 5:
        print("weekend: no session today")   # exchange holidays are not detected
        return
    keep_awake(os.getpid())
    if low := disk.warning(Path(__file__).resolve().parents[1]):   # 08:30, well before the 19:00 refresh
        print(low)
        notify(low)
    spx = drop_unfinished(stamp(retry(lambda: fetch("^GSPC", "2008-01-01")), "spx"), now)
    bars = load_universe_bars()
    old = DATA_RAW_DIR / "history" / "bars.parquet"
    if old.exists():
        extra = pd.read_parquet(old)
        extra["event_time"] = pd.to_datetime(extra.event_time, utc=True).dt.tz_convert("Asia/Kolkata")
        bars = pd.concat([extra[extra.quality_flag != "FAIL"], bars], ignore_index=True)
    latest = DATA_PROCESSED_DIR / "range_latest.json"
    ranges = json.loads(latest.read_text())["forecasts"] if latest.exists() else {}
    out = build(gap_history(bars, spx), spx, load_meetings(), ranges, instrument_ids_as_of(now), now)
    if out is None:
        sys.exit("no US data available")
    now = pd.Timestamp.now(tz="Asia/Kolkata")   # retries may have taken a while
    out["generated"] = now.isoformat(timespec="minutes")
    out["after_open"] = bool(now.time() >= pd.Timestamp("09:15").time())
    tmp = DATA_PROCESSED_DIR / "preopen.tmp"
    tmp.write_text(json.dumps(out))
    tmp.replace(DATA_PROCESSED_DIR / "preopen.json")
    print(f"pre-open list for {out['session']}: US {out['us_move']:+.2%}, results today "
          f"{sum(r['results_today'] for r in out['rows'])}, generated {out['generated']}{' (after the open)' if out['after_open'] else ''}")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
