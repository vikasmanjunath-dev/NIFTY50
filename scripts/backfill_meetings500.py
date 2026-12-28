"""NSE board-meeting dates for every non-Nifty-50 stock that was ever in the liquidity universe (T-156). Resumable."""
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.data.timestamps import write_parquet_atomic, write_text_atomic
from nifty_analyser.documents.ingest import _http_get_json
from nifty_analyser.features.volatility_events import normalise

OUT, DONE = DATA_RAW_DIR / "board_meetings500.parquet", DATA_RAW_DIR / "board_meetings500_done.json"
URL = "https://www.nseindia.com/api/corporate-board-meetings?index=equities&symbol={}&from_date=01-01-2015&to_date={}"


def main() -> int:
    bars = pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "in_universe"])
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run_vol_unseen import n50_symbols
    names = sorted(set(bars[bars.in_universe].symbol) - n50_symbols())
    done = json.loads(DONE.read_text()) if DONE.exists() else {}
    if "--members" in sys.argv:   # daily: look again at today's index members only, so new announcements arrive
        now = set(pd.read_parquet(DATA_PROCESSED_DIR / "bars500.parquet", columns=["symbol", "segment"]).dropna().symbol)
        names, done = sorted(set(names) & now), {}
    parts = [pd.read_parquet(OUT)] if OUT.exists() else []
    until, failed = (pd.Timestamp.now(tz="Asia/Kolkata") + pd.Timedelta(days=120)).strftime("%d-%m-%Y"), []   # NSE filters on the meeting date: ask ahead
    for i, symbol in enumerate(n for n in names if n not in done):
        try:
            records = _http_get_json(URL.format(quote(symbol), until), required=True)
        except Exception as exc:  # noqa: BLE001
            failed.append((symbol, str(exc)[:60]))
            time.sleep(1)
            continue
        part = normalise(records, f"NSE:{symbol}")
        parts.append(part)
        done[symbol] = len(part)
        time.sleep(0.4)
        if i % 100 == 99:
            write_parquet_atomic(pd.concat(parts, ignore_index=True).drop_duplicates(), OUT)
            write_text_atomic(DONE, json.dumps(done))
            print(f"{len(done)}/{len(names)} failed {len(failed)}", flush=True)
    if parts:
        write_parquet_atomic(pd.concat(parts, ignore_index=True).drop_duplicates(), OUT)
    if "--members" not in sys.argv:
        write_text_atomic(DONE, json.dumps(done))
    have = sum(1 for v in done.values() if v)
    print(f"names {len(names)} with dates {have} ({have / len(names):.0%}) failed {len(failed)} {failed[:3]}")
    return 1 if failed else 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
