"""Spike T-348: ASM and GSM surveillance flags. No list is fetched: the exchanges' terms do not allow it
(reports/spike_surveillance.md). Counts the one related dated fact on disk, days traded in series BE or BZ
(trade-for-trade), which is not an ASM or GSM flag.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

BARS = Path(__file__).resolve().parents[2] / "data" / "processed" / "bars500.parquet"


def trade_for_trade(bars: pd.DataFrame) -> dict[str, object]:
    flagged = bars[bars["series"].isin(["BE", "BZ"])]
    return {"rows": len(bars), "symbols": int(bars["symbol"].nunique()), "be_bz_rows": len(flagged),
            "be_bz_symbols": int(flagged["symbol"].nunique()),
            "from": f"{bars['event_time'].min():%Y-%m-%d}", "to": f"{bars['event_time'].max():%Y-%m-%d}"}


def main() -> None:
    print("ASM/GSM history: null (no source may be fetched)")
    if not BARS.exists():
        print("series BE/BZ: null (no bars500.parquet)")
        return
    bars = pd.read_parquet(BARS, columns=["symbol", "series", "event_time"])
    lists = max((BARS.parents[1] / "raw" / "index_lists").iterdir()).glob("*.csv")
    names = {symbol for path in lists for symbol in pd.read_csv(path)["Symbol"]}
    print("series BE/BZ, all symbols:", trade_for_trade(bars))
    print("series BE/BZ, current Nifty 500 names:", trade_for_trade(bars[bars["symbol"].isin(names)]))


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
