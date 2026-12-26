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
from nifty_analyser.data.intraday_bars import IST, action_factors, blank_unverified
from nifty_analyser.features import intraday_state as st
from nifty_analyser.ops.intraday_feed import write_atomic

MIN_NAMES = 0.8   # a session counts only with this share of the fullest recent session's names (two partial days in a row must not pass)


def pick_session(bars: pd.DataFrame) -> tuple[str, pd.Timestamp]:
    """The latest session with enough names (a partial download must not replace 500 rows with 3) and the time its newest stored bar ends, at most 15:30."""
    t = pd.to_datetime(bars.event_time).dt.tz_convert(IST)
    day = t.dt.strftime("%Y-%m-%d")
    names = bars.symbol.groupby(day).nunique().sort_index()
    full = names[names >= MIN_NAMES * names.rolling(10, min_periods=1).max()]
    last = full.index[-1]
    return last, min(t[day == last].max() + st.STEP, pd.Timestamp(f"{last} 15:30", tz=IST))


def main() -> int:
    bars = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_bars" / "interval=5m" / "*.parquet")))], ignore_index=True)
    day, end = pick_session(bars)
    daily = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "turnover_lacs"])
    tags = tg.tags(DATA_RAW_DIR / "index_lists", daily, set(im.CURRENT_SYMBOLS))
    t0 = time.time()
    ctx = st.prepare(bars, day, tags)
    prep = time.time() - t0
    d = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    today = bars[d == day]
    out = st.snapshot(ctx, today, end)
    out = blank_unverified(out, day, action_factors(DATA_RAW_DIR / "corporate_actions.json"), since=max((x for x in d.unique() if x < day), default=None))
    write_atomic(out, DATA_PROCESSED_DIR / "i500_states.parquet")          # the web app reads this file while it is rewritten
    print(f"{day} to {end:%H:%M}: {len(out)} names, {int(out.stale.sum())} stale, prepare {prep:.1f}s")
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
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
