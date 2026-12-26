"""Spike T-310: shareholding pattern and pledge. Counts what the announcements already on disk say; fetches
nothing, because the sources' terms do not allow it (reports/spike_shareholding.md). Titles only: no figures.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parents[2] / "data" / "raw"
FILES = ("announcements_nifty50.parquet", "announcements500.parquet")
PATTERNS = {"shareholding pattern": r"share ?holding pattern", "pledge or encumbrance": r"pledg|encumb"}


def count_announcements(patterns: dict[str, str]) -> None:
    """For each local announcement file: its span, and how many rows and companies match each pattern."""
    for name in FILES:
        if not (RAW / name).exists():
            print(f"{name}: null (not on disk)")
            continue
        rows = pd.read_parquet(RAW / name)
        words = rows["category"].fillna("") + " | " + rows["text" if "text" in rows else "headline"].fillna("")
        print(f"{name}: {len(rows)} rows, {rows['instrument_id'].nunique()} companies, "
              f"{rows['event_time'].min():%Y-%m-%d} to {rows['event_time'].max():%Y-%m-%d}")
        for label, pattern in patterns.items():
            match = rows[words.str.contains(pattern, case=False, regex=True)]
            print(f"  {label}: {len(match)} rows, {match['instrument_id'].nunique()} companies")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    count_announcements(PATTERNS)
