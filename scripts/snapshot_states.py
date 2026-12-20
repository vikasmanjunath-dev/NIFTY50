"""Build the intraday state table for the last stored session (T-179, KR8.6). With --time, take 20 snapshots through that session and write
reports/intraday_snapshot_timing.json (p50 and p95 seconds; target p95 <= 20 s)."""
import glob
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data import instrument_master as im
from nifty_analyser.data import intraday_tags as tg
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.features import intraday_state as st


def main() -> int:
    bars = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_bars" / "interval=5m" / "*.parquet")))], ignore_index=True)
    day = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d").max()
    daily = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "turnover_lacs"])
    tags = tg.tags(DATA_RAW_DIR / "index_lists", daily, set(im.CURRENT_SYMBOLS))
    t0 = time.time()
    ctx = st.prepare(bars, day, tags)
    prep = time.time() - t0
    d = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    today = bars[d == day]
    end = pd.Timestamp(f"{day} 15:30", tz=IST)
    out = st.snapshot(ctx, today, end)
    out.to_parquet(DATA_PROCESSED_DIR / "i500_states.parquet", index=False)
    print(f"{day}: {len(out)} names, prepare {prep:.1f}s")
    if "--time" in sys.argv[1:]:
        times = []
        for k in range(20):
            asof = pd.Timestamp(f"{day} 09:30", tz=IST) + pd.Timedelta(minutes=5 * int(k * 70 / 19))
            t0 = time.time()
            st.snapshot(ctx, today, asof)
            times.append(time.time() - t0)
        rep = {"day": day, "names": int(len(out)), "prepare_seconds": round(prep, 2), "snapshots": 20, "p50_seconds": round(float(np.percentile(times, 50)), 2),
               "p95_seconds": round(float(np.percentile(times, 95)), 2), "max_seconds": round(max(times), 2), "target_p95_seconds": 20}
        (PROJECT_ROOT / "reports" / "intraday_snapshot_timing.json").write_text(json.dumps(rep, indent=1))
        print(rep)
    return 0


if __name__ == "__main__":
    sys.exit(main())
