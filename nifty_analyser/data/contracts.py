"""What each stored source must look like: columns, row floor, freshness, ranges (T-249).
`check_all` only reports. `hold_aside` also sets a damaged file aside and puts the last good copy back; nothing is deleted."""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from datetime import date

import pandas as pd

from nifty_analyser.config import DATA_RAW_DIR


@dataclass(frozen=True)
class Contract:
    file: str
    columns: tuple[str, ...]
    min_rows: int
    max_age_days: int
    date_column: str = "event_time"
    positive: tuple[str, ...] = ()


BAR = ("instrument_id", "event_time", "available_time", "open", "high", "low", "close", "volume", "quality_flag")
SERIES = ("series_name", "event_time", "available_time", "close")
FLOW = ("series_name", "event_time", "available_time", "net_investment_cr")
CONTRACTS = (
    Contract("NSE_NIFTY50_INDEX.parquet", BAR, 1000, 4, positive=("close",)),
    Contract("macro_india_vix.parquet", SERIES, 1000, 4, positive=("close",)),
    Contract("macro_usd_inr.parquet", SERIES, 1000, 7, positive=("close",)),
    Contract("macro_brent_crude.parquet", SERIES, 1000, 7, positive=("close",)),
    Contract("announcements_nifty50.parquet", ("instrument_id", "available_time", "category", "text"), 10000, 4, "available_time"),
    Contract("board_meetings.parquet", ("instrument_id", "meeting_date", "available_time"), 1000, 30, "available_time"),
    Contract("delivery_nifty50.parquet", ("instrument_id", "event_time", "delivery_pct"), 10000, 10),
    Contract("fii_flow_nifty50.parquet", FLOW, 500, 10),
    Contract("fundamentals_nifty50.parquet", ("instrument_id", "event_time", "available_time", "revenue", "profit", "eps_basic"), 500, 140, "available_time"),
)


def check(frame: pd.DataFrame, contract: Contract, today: date) -> list[str]:
    """Every way `frame` breaks its contract; empty when it holds."""
    missing = [c for c in contract.columns if c not in frame]
    if missing:
        return [f"missing columns: {', '.join(missing)}"]
    out = []
    if len(frame) < contract.min_rows:
        out.append(f"only {len(frame)} rows, expected at least {contract.min_rows}")
    if len(frame):
        age = (today - pd.Timestamp(frame[contract.date_column].max()).date()).days
        if age > contract.max_age_days:
            out.append(f"newest {contract.date_column} is {age} days old, limit {contract.max_age_days}")
    for c in contract.positive:
        if (frame[c] <= 0).any():
            out.append(f"{c} has values at or below zero")
    return out


def check_all(today: date, folder=DATA_RAW_DIR, contracts=CONTRACTS) -> dict[str, list[str]]:
    out = {}
    for c in contracts:
        try:
            problems = check(pd.read_parquet(folder / c.file), c, today)
        except (OSError, ValueError) as exc:
            problems = [f"unreadable: {type(exc).__name__}"]
        if problems:
            out[c.file] = problems
    return out


def hold_aside(today: date, keep, folder=DATA_RAW_DIR, contracts=CONTRACTS) -> list[str]:
    """Keep a copy of each file that is sound; where one is damaged, move it to `keep`/quarantine and restore the copy.
    Old age is not damage (the older copy would be older still). Returns what was done."""
    done = []
    good = keep / "good"
    for c in contracts:
        live = folder / c.file
        try:
            damage = [p for p in check(pd.read_parquet(live), c, today) if not p.startswith("newest ")]
        except (OSError, ValueError) as exc:
            damage = [f"unreadable: {type(exc).__name__}"]
        if not damage:
            good.mkdir(parents=True, exist_ok=True)
            shutil.copy2(live, good / (c.file + ".tmp"))
            os.replace(good / (c.file + ".tmp"), good / c.file)
        elif (good / c.file).exists():
            (keep / "quarantine").mkdir(parents=True, exist_ok=True)
            if live.exists():
                os.replace(live, keep / "quarantine" / f"{today}-{c.file}")
            shutil.copy2(good / c.file, live)
            done.append(f"{c.file}: {damage[0]}; set aside, last good copy restored")
        else:
            done.append(f"{c.file}: {damage[0]}; no good copy to restore")
    return done
