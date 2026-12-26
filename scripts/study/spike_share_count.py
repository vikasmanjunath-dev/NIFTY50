"""Spike T-309: share count and market cap. Reads AMFI's earliest and latest half-year market-cap lists (two
requests, held in memory, nothing saved: see reports/spike_share_count.md for the terms) and measures how steady
a share count implied by local profit and EPS is.
"""
from __future__ import annotations

import io
import time
import urllib.request
from pathlib import Path

import openpyxl
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
AGENT = {"User-Agent": "research-client/1.0"}
LISTS = {
    "2017-07..12": "https://www.amfiindia.com/Themes/Theme1/downloads/Avg.%20Market%20Capitalization%20of%20listed"
                   "%20companies%20during%20-Jul-Dec%202017.xlsx",
    "2026-01..06": "https://portal.amfiindia.com/spages/AverageMarketCapitalization30Jun2026.xlsx",
}


def universe_isins() -> set[str]:
    """ISINs on the newest saved Nifty 100, Midcap 150 and Smallcap 250 lists."""
    folder = max((ROOT / "data" / "raw" / "index_lists").iterdir())
    return {isin for path in folder.glob("*.csv") for isin in pd.read_csv(path)["ISIN Code"]}


def amfi_list(url: str) -> tuple[str | None, list[str], set[str]]:
    """The server's Last-Modified date, the header row and every ISIN in the workbook."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=60) as response:
        modified, content = response.headers.get("Last-Modified"), response.read()
    rows = openpyxl.load_workbook(io.BytesIO(content), read_only=True).worksheets[0].iter_rows(values_only=True)
    header, isins = [], set()
    for row in rows:
        cells = [str(c).strip() for c in row if c is not None]
        if not header and "ISIN" in cells:
            header = [" ".join(c.split()) for c in cells]
        isins.update(c for c in cells if len(c) == 12 and c.startswith("IN"))
    return modified, header, isins


def implied_share_steadiness(fundamentals: pd.DataFrame) -> dict[str, float]:
    """Quarter-on-quarter change in profit / EPS. Splits, bonuses and minority interest all move it."""
    usable = fundamentals[(fundamentals["quality_flag"] != "FAIL") & (fundamentals["eps_basic"].abs() >= 1)]
    usable = usable.sort_values(["instrument_id", "event_time"])
    shares = usable["profit"] / usable["eps_basic"]
    change = shares[shares > 0].groupby(usable["instrument_id"]).pct_change().abs().dropna()
    return {"changes": int(change.size), "median": round(float(change.median()), 4),
            "over_5pct": round(float((change > 0.05).mean()), 3)}


def main() -> None:
    wanted = universe_isins()
    for period, url in LISTS.items():
        try:
            modified, header, isins = amfi_list(url)
            print(f"AMFI {period}: {len(isins)} ISINs, {len(wanted & isins)} of {len(wanted)} current Nifty 500 names, "
                  f"Last-Modified={modified}\n  columns: {header}")
        except Exception as exc:  # noqa: BLE001
            print(f"AMFI {period}: null ({exc})")
        time.sleep(3)
    path = ROOT / "data" / "raw" / "fundamentals_nifty50.parquet"
    print("implied shares (profit/EPS):",
          implied_share_steadiness(pd.read_parquet(path)) if path.exists() else "null (no local file)")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
