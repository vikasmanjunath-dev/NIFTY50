"""Storage plan and rotation for intraday bars (T-165, T-319, D-012, A-11, R-22): monthly Parquet files per interval, 1-minute kept 90 days, 5- and 15-minute 3 years.
`size_report` measures what is stored and projects the full-retention size; `plan` lists what retention would trim and never changes a file;
`apply` (run only with an explicit flag in the script) rewrites a month without its expired rows, or removes a file that has none left.
Only the collected store is rotated. The research set (intraday_research) is kept back to 2022 on purpose (D-012) and is never passed in."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from nifty_analyser.data.intraday_bars import IST
from nifty_analyser.data.timestamps import write_parquet_atomic

KEEP_DAYS = {"1m": 90, "5m": 1095, "15m": 1095}
SESSIONS_PER_YEAR = 250
BUDGET_BYTES = int(1.2 * 1024 ** 3)       # A-11


def _files(root: Path, interval: str) -> list[Path]:
    return sorted((root / f"interval={interval}").glob("*.parquet"))


def size_report(root: Path, keep: dict | None = None) -> dict:
    """Bytes and sessions stored per interval, bytes per session, and the projected size when each interval holds its full retention."""
    keep, out, total = keep or KEEP_DAYS, {}, 0
    for interval, days in keep.items():
        files = _files(root, interval)
        if not files:
            continue
        size = sum(f.stat().st_size for f in files)
        t = pd.concat([pd.read_parquet(f, columns=["event_time"]) for f in files]).event_time
        sessions = int(pd.to_datetime(t).dt.tz_convert(IST).dt.strftime("%Y-%m-%d").nunique())
        per_session = size / sessions
        projected = per_session * days * SESSIONS_PER_YEAR / 365
        out[interval] = {"files": len(files), "bytes": size, "sessions": sessions, "bytes_per_session": round(per_session), "keep_days": days,
                         "projected_bytes": round(projected)}
        total += projected
    out["projected_total_bytes"], out["budget_bytes"], out["within_budget"] = round(total), BUDGET_BYTES, total <= BUDGET_BYTES
    return out


def cutoff(today, days: int) -> pd.Timestamp:
    """Bars that start before this are expired. A date without a time zone is read as IST."""
    t = pd.Timestamp(today)
    return (t.tz_localize(IST) if t.tzinfo is None else t.tz_convert(IST)) - pd.Timedelta(days=days)


def plan(root: Path, today, keep: dict | None = None) -> list[dict]:
    """Per file: `drop` when every row is older than the retention cutoff, `trim` when some are, else nothing listed."""
    keep, steps = keep or KEEP_DAYS, []
    for interval, days in keep.items():
        limit = cutoff(today, days)
        for f in _files(root, interval):
            t = pd.to_datetime(pd.read_parquet(f, columns=["event_time"]).event_time)
            old = int((t < limit).sum())
            if old:
                steps.append({"file": str(f), "interval": interval, "action": "drop" if old == len(t) else "trim", "rows_expired": old, "rows": len(t)})
    return steps


def apply(steps: list[dict], today, keep: dict | None = None) -> None:
    keep = keep or KEEP_DAYS
    for s in steps:
        f = Path(s["file"])
        if s["action"] == "drop":
            f.unlink()
            continue
        df = pd.read_parquet(f)
        write_parquet_atomic(df[pd.to_datetime(df.event_time) >= cutoff(today, keep[s["interval"]])], f)
