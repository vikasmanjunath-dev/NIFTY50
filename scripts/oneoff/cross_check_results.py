"""Compare stored quarterly profit with a second, independent provider (Yahoo). Report only; changes nothing.
Run: python3 scripts/oneoff/cross_check_results.py [NSE:TCS ...]"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from nifty_analyser.data.instrument_master import get_instrument, ingestible_instrument_ids
from nifty_analyser.data.store import load_combined_fundamentals

# Yahoo states profit both before and after minority shareholders; a filing's figure is the former.
ROWS = ("Net Income Including Noncontrolling Interests", "Net Income")
TOLERANCE = 0.02


def compare(mine: pd.DataFrame, theirs: pd.DataFrame) -> tuple[int, list[str]]:
    """``mine``: event_time and profit (rupees). ``theirs``: Yahoo's quarterly income statement.
    A quarter agrees if either of Yahoo's two profit rows is within ``TOLERANCE``."""
    ours = {str(pd.Timestamp(t).date()): p for t, p in zip(mine.event_time, mine.profit) if pd.notna(p)}
    compared, differences = 0, []
    for column in theirs.columns:
        end = str(pd.Timestamp(column).date())
        values = [float(theirs.at[r, column]) for r in ROWS if r in theirs.index and pd.notna(theirs.at[r, column])]
        if end not in ours or not values:
            continue
        compared += 1
        if min(abs(ours[end] - v) / max(abs(v), 1.0) for v in values) > TOLERANCE:
            differences.append(f"{end}: ours {ours[end] / 1e7:,.0f} cr, Yahoo {values[0] / 1e7:,.0f} cr")
    return compared, differences


def run(ids) -> int:
    import yfinance as yf

    stored = load_combined_fundamentals()
    total, agree, silent = 0, 0, []
    for iid in ids or ingestible_instrument_ids():
        try:
            theirs = yf.Ticker(get_instrument(iid).yahoo_ticker).quarterly_income_stmt
        except Exception as exc:  # noqa: BLE001
            print(f"{iid}: Yahoo unavailable ({exc})")
            theirs = None
        if theirs is None or theirs.empty:
            silent.append(iid)
            continue
        compared, differences = compare(stored[stored.instrument_id == iid], theirs)
        if differences:
            currency = yf.Ticker(get_instrument(iid).yahoo_ticker).info.get("financialCurrency")
            if currency and currency != "INR":       # not comparable with rupee filings
                print(f"{iid}: not compared, Yahoo states it in {currency}")
                continue
        total += compared
        agree += compared - len(differences)
        for line in differences:
            print(f"{iid} {line}", flush=True)
    print(f"{agree} of {total} quarters agree within {TOLERANCE:.0%}; no Yahoo statement for {len(silent)}: {silent}")
    return 0


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    sys.exit(run(sys.argv[1:]))
