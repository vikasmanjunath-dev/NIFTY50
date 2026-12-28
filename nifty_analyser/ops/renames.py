"""Old NSE symbols and what each is called now, from the exchange's symbol-change list (F-202)."""
from __future__ import annotations

from pathlib import Path

import pandas as pd


def renames(raw: Path) -> dict[str, list[str]]:
    """{old symbol: [current symbol, date of the latest change]}; empty when the list is missing or unreadable."""
