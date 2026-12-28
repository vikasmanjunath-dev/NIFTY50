"""F-308: log tomorrow's Nifty 50 index range bands (linear model and EWMA) before the open. Rule: docs/INDEX_RANGE_FORWARD_RULE.md.
Appends to its own hash-chained ledger, one row per data date; nothing is shown in the app. scripts/daily_refresh.py runs it;
by hand: python3 scripts/record_index_range.py"""
import sys
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts" / "study")]
import run_index_range as study  # noqa: E402

from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR  # noqa: E402
from nifty_analyser.ops.audit import AuditLog  # noqa: E402

IST = ZoneInfo("Asia/Kolkata")
KIND = "index_range"


def next_weekday(day):
    day += timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    return day


def record(bars: pd.DataFrame, vix: pd.Series, ledger: AuditLog, now: datetime, fetched: datetime | None = None) -> dict | None:
    """The new ledger entry, or None when this data date is already logged."""
    rows = study.build(bars, vix, keep_open=True)
    last = rows.iloc[[-1]]
    newest_bar = study.day(bars.available_time).max()
    if last.date.iloc[0] != newest_bar:
        raise ValueError(f"the newest session ({newest_bar:%Y-%m-%d}) is missing an input, such as India VIX; nothing logged")
    data_day = last.date.iloc[0].date()
    # a bar fetched before the close is stamped 15:30 all the same, and a logged date can never be corrected
    closed = pd.to_datetime(bars.available_time, utc=True).max()
    if min(now, fetched or now) < closed:
        raise ValueError(f"the {data_day} bar was not complete when fetched or has not closed yet; nothing logged")
    target = next_weekday(data_day)     # exchange holidays are not known ahead; on one, the row is graded against the next session
    train = rows[rows.outcome < pd.Timestamp(year=target.year, month=1, day=1)]
    bands = study.bands_for_year(train, last)
    payload = {"data_date": str(data_day), "late": now.astimezone(IST) >= datetime.combine(target, time(9, 15), IST), "train_rows": len(train),
               **{name: [round(float(v), 6) for v in bands[name][0]] for name in ("linear", "ewma")}}
    return ledger.append(KIND, payload, unless=lambda es: any(e["payload"]["data_date"] == str(data_day) for e in es))


def main() -> int:
    source = DATA_RAW_DIR / "global" / "nifty.parquet"
    bars = pd.read_parquet(source)
    parts = [pd.read_parquet(DATA_RAW_DIR / "history" / "india_vix.parquet"), pd.read_parquet(DATA_RAW_DIR / "macro_india_vix.parquet")]
    vix = pd.concat([p[p.quality_flag != "FAIL"] for p in parts])
    ledger = AuditLog(DATA_PROCESSED_DIR / "index_range_ledger.jsonl")
    entry = record(bars, vix.assign(date=study.day(vix.event_time)).groupby("date").close.last(), ledger, datetime.now(IST), datetime.fromtimestamp(source.stat().st_mtime, IST))
    print("already logged for the newest session" if entry is None else entry["payload"])
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(main())
