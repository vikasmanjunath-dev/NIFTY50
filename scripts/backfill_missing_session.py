"""Fetch from NSE a trading session the price vendor omits (B-44) or serves as a placeholder (B-104) into data/raw/missing_sessions.parquet.
Run once: python3 scripts/backfill_missing_session.py 2026-02-01 2026-02-02   (missing day, next day both sources have)"""
import io
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.data.bhavcopy import fetch_bhavcopy_csv
from nifty_analyser.data.corrections import MISSING_PATH
from nifty_analyser.data.instrument_master import NIFTY50
from nifty_analyser.data.timestamps import write_parquet_atomic


OLD_SYMBOLS = {"ZOMATO": "NSE:ETERNAL"}   # the symbol an exchange file of an earlier date uses (renamed April 2025)


def rows(day: str) -> pd.DataFrame:
    text = fetch_bhavcopy_csv(pd.Timestamp(day))
    if text is None:
        sys.exit(f"NSE has no file for {day}")
    f = pd.read_csv(io.StringIO(text), skipinitialspace=True)
    f.columns = [c.strip() for c in f.columns]
    if pd.to_datetime(str(f.DATE1.iloc[0]).strip(), dayfirst=True).strftime("%Y-%m-%d") != day:
        sys.exit(f"the file served for {day} is for another date")
    f = f[f.SERIES.astype(str).str.strip() == "EQ"]
    names = {s: iid for iid, i in NIFTY50.items() for s in (i.symbol, *i.aliases)}
    names |= OLD_SYMBOLS
    f = f.assign(instrument_id=f.SYMBOL.astype(str).str.strip().map(names)).dropna(subset=["instrument_id"])
    cols = {"OPEN_PRICE": "open", "HIGH_PRICE": "high", "LOW_PRICE": "low", "CLOSE_PRICE": "close", "TTL_TRD_QNTY": "volume"}
    return f[["instrument_id", *cols]].rename(columns=cols).astype({c: float for c in cols.values()})


if __name__ == "__main__":
    day, anchor = sys.argv[1:3]
    new = rows(day).merge(rows(anchor)[["instrument_id", "close"]].rename(columns={"close": "anchor_close"}), on="instrument_id")
    new = new.assign(day=day, anchor_day=anchor)
    if MISSING_PATH.exists():
        old = pd.read_parquet(MISSING_PATH)
        new = pd.concat([old[old.day != day], new], ignore_index=True)
    write_parquet_atomic(new, MISSING_PATH)
    print(f"{MISSING_PATH.name}: {len(new)} rows")
