"""Store and verify bar-by-bar states for one stored session (T-193). `python3 scripts/replay_day.py [YYYY-MM-DD]` (default: the last session).
Writes data/processed/i500_replay/<day>.parquet and reports/intraday_replay.json."""
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, PROJECT_ROOT
from nifty_analyser.data import instrument_master as im
from nifty_analyser.data import intraday_tags as tg
from nifty_analyser.data.intraday_bars import IST, load_stored
from nifty_analyser.features import intraday_state as st
from nifty_analyser.ops import intraday_replay as rp


def main() -> int:
    bars = load_stored(DATA_RAW_DIR)
    d = pd.to_datetime(bars.event_time).dt.tz_convert(IST).dt.strftime("%Y-%m-%d")
    args = [a for a in sys.argv[1:] if not a.startswith("-")]
    day = args[0] if args else d.max()
    if day not in set(d):          # also a typing error: nothing to replay must not overwrite the stored report
        print(f"No stored 5-minute bars for {day!r}. Write the date as YYYY-MM-DD; stored sessions run {d.min()} to {d.max()}.")
        return 2
    daily = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "event_time", "turnover_lacs"])
    tags = tg.tags(DATA_RAW_DIR / "index_lists", daily, set(im.CURRENT_SYMBOLS))
    ctx = st.prepare(bars, day, tags)
    folder = DATA_PROCESSED_DIR / "i500_replay"
    rows = rp.store_day(ctx, bars[d == day], folder)
    res = rp.verify_day(ctx, bars[d == day], folder)
    res["rows_stored"] = rows
    (PROJECT_ROOT / "reports" / "intraday_replay.json").write_text(json.dumps(res, indent=1))
    print(res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
