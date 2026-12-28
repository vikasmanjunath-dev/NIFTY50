"""One-time backfill of NSE delivery data: one request per weekday covers the whole exchange.
Run: python3 scripts/backfill_delivery.py  (resumable: skips dates already in the cache)"""
from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.bhavcopy import DELIVERY_COLUMNS, fetch_bhavcopy_csv, parse_bhavcopy

PATH = DATA_RAW_DIR / "delivery_nifty50.parquet"
START = "2021-01-01"


def save(frame: pd.DataFrame) -> None:
    """Written beside the file and moved into place, so a reader or a killed run never sees half a file."""
    tmp = PATH.with_suffix(".tmp")
    frame.to_parquet(tmp, index=False)
    tmp.replace(PATH)


def pending_days(done: set[str], today: pd.Timestamp, recent: bool = False) -> list[pd.Timestamp]:
    """Weekdays with no stored rows. ``recent`` looks only from two weeks before the newest stored date, so the
    daily run does not ask for every old market holiday again."""
    start = max(pd.Timestamp(START), pd.Timestamp(max(done)) - pd.Timedelta(days=14)) if recent and done else START
    return [d for d in pd.bdate_range(start, today) if d.strftime("%Y-%m-%d") not in done]


def run(recent: bool = False) -> int:
    parts = [pd.read_parquet(PATH)] if PATH.exists() else []
    done = set(pd.to_datetime(parts[0]["event_time"], utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")) if parts else set()
    days = pending_days(done, pd.Timestamp.today().normalize(), recent)
    print(f"{len(days)} weekdays to fetch ({len(done)} dates already cached)")
    got = skipped = failed = 0
    bad: list[str] = []
    for i, day in enumerate(days, 1):
        try:
            text = fetch_bhavcopy_csv(day)
        except RuntimeError as exc:
            print("FAILED", day.date(), exc)
            failed += 1
            continue
        try:
            df = parse_bhavcopy(text, day) if text else pd.DataFrame(columns=DELIVERY_COLUMNS)
        except Exception as exc:  # noqa: BLE001  (a malformed archive file must not abort or hide a date)
            bad.append(day.strftime("%Y-%m-%d"))
            print("UNPARSEABLE", day.date(), type(exc).__name__, str(exc)[:80], flush=True)
            continue
        if df.empty:
            skipped += 1
        else:
            parts.append(df)
            got += 1
        if i % 100 == 0:
            save(pd.concat(parts, ignore_index=True))
            print(f"{i}/{len(days)} fetched={got} non-trading={skipped}", flush=True)
        time.sleep(0.25)
    out = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=DELIVERY_COLUMNS)
    if parts:
        save(out)
    print("Unparseable dates:", bad)
    print(f"Wrote {len(out)} rows, {out['event_time'].nunique()} dates, quality: {out['quality_flag'].value_counts().to_dict()}")
    return 1 if failed else 0     # the daily run must list a refresh that could not download


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(run(recent="--recent" in sys.argv[1:]))
