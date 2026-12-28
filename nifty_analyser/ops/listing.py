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
            return None
        listed = pd.read_csv(raw / "equity_list.csv", skipinitialspace=True).rename(columns=str.strip)
        day = listed.loc[listed.SYMBOL.str.strip() == symbol, "DATE OF LISTING"].iloc[0]
        return {"listed": str(datetime.strptime(day.strip(), "%d-%b-%Y").date()), "sessions": sessions}
    except (OSError, KeyError, IndexError, ValueError, AttributeError):
        return None


def names(raw: Path) -> dict[str, str]:
    """Symbol to company name from the exchange's list; empty when the file is missing or unreadable (F-402)."""
    try:
        listed = pd.read_csv(raw / "equity_list.csv", skipinitialspace=True, dtype=str).rename(columns=str.strip)
        pairs = listed[["SYMBOL", "NAME OF COMPANY"]].dropna()
        return {s.strip(): n.strip() for s, n in pairs.itertuples(index=False)}
    except (OSError, KeyError, ValueError):
        return {}
