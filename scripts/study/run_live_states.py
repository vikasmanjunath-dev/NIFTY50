"""Keep data/processed/i500_states.parquet current through a session (T-181).

  python3 scripts/study/run_live_states.py                 live: poll Yahoo three seconds after every 5-minute boundary, 09:15 to 15:35 India time, weekdays
  python3 scripts/study/run_live_states.py --simulate DAY  replay a stored session through the same publisher into i500_states_sim.parquet and write
                                                    reports/intraday_feed_sim.json (compute time is real, the clock is simulated)
Local only. Reads public Yahoo bars; no credential, no order."""
import glob
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("", "study", "oneoff")]
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data import instrument_master as im
from nifty_analyser.data import intraday_tags as tg
from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.features import intraday_state as st
from nifty_analyser.ops import intraday_feed as fd


def _context(bars: pd.DataFrame, day: str) -> st.Context:
    daily = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "turnover_lacs"])
    return st.prepare(bars, day, tg.tags(DATA_RAW_DIR / "index_lists", daily, set(im.CURRENT_SYMBOLS)))


def _stored() -> pd.DataFrame:
    return pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(str(DATA_RAW_DIR / "intraday_bars" / "interval=5m" / "*.parquet")))], ignore_index=True)


def simulate(day: str) -> dict:
    bars = _stored()
    d = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    ctx = _context(bars[d < day], day)
    pub = fd.Publisher(fd.ReplayFeed(bars[d == day]), ctx, DATA_PROCESSED_DIR / "i500_states_sim.parquet")
    now, end, published = fd.due(pd.Timestamp(f"{day} 09:15", tz=IST)), pd.Timestamp(f"{day} 15:31", tz=IST), 0
    while now <= end:
        published += pub.step(now)["published"]
        now = fd.due(now)
    lat = np.array(pub.latencies)
    rep = {"day": day, "names": int(len(pd.read_parquet(DATA_PROCESSED_DIR / "i500_states_sim.parquet"))), "polls_published": published, "errors": pub.errors,
           "bar_to_table_p50_s": round(float(np.percentile(lat, 50)), 2), "bar_to_table_p95_s": round(float(np.percentile(lat, 95)), 2), "max_s": round(float(lat.max()), 2),
           "target_p95_s": 10, "note": "Replay clock; compute time is real. It excludes the network time of a live Yahoo poll, which is not yet measured (needs a trading day)."}
    (PROJECT_ROOT / "reports" / "intraday_feed_sim.json").write_text(json.dumps(rep, indent=1))
    return rep


def live() -> int:
    from scripts.fetch_intraday_yahoo import symbols_500
    bars = _stored()
    now = pd.Timestamp.now(tz=IST)
    ctx = _context(bars, now.strftime("%Y-%m-%d"))
    pub = fd.Publisher(fd.YahooFeed(symbols_500()), ctx, DATA_PROCESSED_DIR / "i500_states.parquet")
    close = pd.Timestamp(f"{now:%Y-%m-%d} 15:35", tz=IST)
    if now.weekday() >= 5 or now > close:
        print("Not a trading session right now; nothing to do.")
        return 0
    while True:
        now = pd.Timestamp.now(tz=IST)
        if now > close:
            return 0
        wake = fd.due(now)
        time.sleep(max(0.0, (wake - now).total_seconds()))
        print(json.dumps({"at": wake.isoformat(), **pub.step(pd.Timestamp.now(tz=IST))}), flush=True)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    if "--simulate" in sys.argv:
        print(simulate(sys.argv[sys.argv.index("--simulate") + 1]))
        sys.exit(0)
    sys.exit(live())
