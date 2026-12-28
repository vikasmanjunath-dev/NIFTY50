"""Backfill FII (2021-01 -> today, ~70 monthly requests) and DII (2026-06 -> today) net equity flow.
Run: python3 scripts/backfill_fii_dii.py"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from nifty_analyser.config import DATA_RAW_DIR
from nifty_analyser.data.fii_dii import ingest_dii_flow, ingest_fii_flow


def merge(path, new: pd.DataFrame) -> pd.DataFrame:
    """Stored rows plus newly fetched ones. A stored figure is replaced only by another figure, never by a gap,
    so a failed download cannot erase history."""
    if path.exists():
        old = pd.read_parquet(path)
        keep_old = old[~old.event_time.isin(new.loc[new.quality_flag != "FAIL", "event_time"])]
        new = pd.concat([keep_old, new[~new.event_time.isin(keep_old.event_time)]], ignore_index=True)
    return new.sort_values("event_time").reset_index(drop=True)


def since(path, default: str) -> str:
    """Forty days before the newest stored date (covers late publications), or ``default`` for a first run."""
    if not path.exists():
        return default
    newest = pd.to_datetime(pd.read_parquet(path).event_time, utc=True).max()
    return (newest - pd.Timedelta(days=40)).strftime("%Y-%m-%d")


def run() -> int:
    """1 when a series returned nothing: the 40 days asked for always hold sessions, so the download failed."""
    silent = []
    today = pd.Timestamp.today().normalize().strftime("%Y-%m-%d")
    for label, name, fetch, first in (("FII", "fii_flow_nifty50.parquet", ingest_fii_flow, "2021-01-01"),
                                      ("DII", "dii_flow_nifty50.parquet", ingest_dii_flow, "2026-05-01")):
        path = DATA_RAW_DIR / name
        new = fetch(since(path, first), today)
        if new.empty:
            silent.append(label)
            print(f"{label}: nothing returned, keeping the stored file", flush=True)
            continue
        out = merge(path, new)
        tmp = path.with_suffix(".tmp")          # moved into place: never half a file
        out.to_parquet(tmp, index=False)
        tmp.replace(path)
        print(f"{label}: {len(out)} rows to {out.event_time.max()}", flush=True)
    return 1 if silent else 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(run())
