"""A stock with less than a year of sessions makes every "usual" figure thin; say so, with its listing date (F-218)."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pandas as pd

ENOUGH = 250


def short_history(raw: Path, processed: Path, symbol: str) -> dict | None:
    """{listed, sessions} when fewer than 250 sessions are stored; None otherwise or when either file cannot say."""
    try:
        sessions = len(pd.read_parquet(processed / "bars500.parquet", columns=["symbol"], filters=[("symbol", "==", symbol)]))
        if not 0 < sessions < ENOUGH:
