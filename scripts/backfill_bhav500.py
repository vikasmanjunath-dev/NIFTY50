"""Download NSE daily files for every date not yet held and store all stocks by year (T-128, T-134). Safe to rerun.

    python3 scripts/backfill_bhav500.py                  # from 2020 to today
    python3 scripts/backfill_bhav500.py --start 2026-12-01
"""
import argparse
import json
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.bhav500 import done_dates, merge_year, parse
from nifty_analyser.data.bhavcopy import fetch_bhavcopy_csv
from nifty_analyser.data.timestamps import write_text_atomic

STORE = DATA_RAW_DIR / "bhav500"
MIN_FREE_GB = 5


def fetch(date: pd.Timestamp):
    try:
        text = fetch_bhavcopy_csv(date)
    except RuntimeError:
        return date, None, "failed"
    time.sleep(0.2)
    if text is None:
        return date, None, "none"
    try:
        rows = parse(text, date)
    except (KeyError, ValueError):     # a web page or a cut-off file instead of the CSV
        return date, None, "failed"
    return date, rows, "ok" if len(rows) else "none"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2020-01-01")
    ap.add_argument("--again", action="store_true", help="ask for dates already held too (after a parser change); stored rows are replaced, never duplicated")
    args = ap.parse_args()
    now = pd.Timestamp.now(tz="Asia/Kolkata")
    last = (now - pd.Timedelta(hours=21)).tz_localize(None).normalize()   # a day's file is used only once published
    have = set() if args.again else done_dates(STORE)
    todo = [d for d in pd.date_range(args.start, last) if d.strftime("%Y-%m-%d") not in have]
    print(f"{len(todo)} dates to request")
    none_path, failed, added = STORE / "no_session.json", [], 0
    none = set(json.loads(none_path.read_text())) if none_path.exists() else set()
    for i in range(0, len(todo), 60):
        if shutil.disk_usage(DATA_RAW_DIR).free < MIN_FREE_GB * 1e9:
            print(f"stopped: less than {MIN_FREE_GB} GB free")
            return 1
        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(fetch, todo[i:i + 60]))
        good = [rows for _, rows, status in results if status == "ok"]
        if good:
            merge_year(STORE, pd.concat(good, ignore_index=True))
            added += sum(map(len, good))
        # a recent date with no file may only be late: ask again next time
        none |= {d.strftime("%Y-%m-%d") for d, _, status in results if status == "none" and d < last - pd.Timedelta(days=7)}
        failed += [str(d.date()) for d, _, status in results if status == "failed"]
        STORE.mkdir(parents=True, exist_ok=True)
        write_text_atomic(none_path, json.dumps(sorted(none)))
        print(f"{min(i + 60, len(todo))}/{len(todo)} rows+{added} failed={len(failed)}", flush=True)
    size = sum(p.stat().st_size for p in STORE.glob("*.parquet")) / 1e6
    print(f"done: {added} rows added, store {size:.0f} MB, failed {failed[:10]}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
