"""Whole-market daily bars from NSE's ``sec_bhavdata_full`` file: one request per date covers every stock (D-008).

Prices are as published (unadjusted). ``prev_close`` is kept so adjustment factors can be derived and checked (T-129)."""
from __future__ import annotations

import io
import json
from pathlib import Path

import pandas as pd

from nifty_analyser.data.timestamps import to_ist

SERIES = ("EQ", "BE", "BZ", "RR", "IV")   # normal, trade-to-trade (small caps move between them), and REITs / InvITs that sit in the index
REPORT_HOUR_IST = 21
_COLUMNS = {"PREV_CLOSE": "prev_close", "OPEN_PRICE": "open", "HIGH_PRICE": "high", "LOW_PRICE": "low", "CLOSE_PRICE": "close",
            "AVG_PRICE": "vwap", "TTL_TRD_QNTY": "volume", "TURNOVER_LACS": "turnover_lacs", "NO_OF_TRADES": "trades",
            "DELIV_QTY": "delivery_qty", "DELIV_PER": "delivery_pct"}
COLUMNS = ["symbol", "series", "event_time", "available_time", *_COLUMNS.values()]


def parse(csv_text: str, requested: pd.Timestamp) -> pd.DataFrame:
    """Equity rows of one file; empty when the file is for another date (NSE answers some holidays with the previous day's file)."""
    df = pd.read_csv(io.StringIO(csv_text), skipinitialspace=True, dtype=str)
    df.columns = [c.strip() for c in df.columns]
    day = requested.normalize()
    dates = pd.to_datetime(df["DATE1"].str.strip(), format="mixed", dayfirst=True).dt.normalize()
    df = df[df["SERIES"].str.strip().isin(SERIES)]
    if df.empty or (dates != day).any():
        return pd.DataFrame(columns=COLUMNS)
    out = pd.DataFrame({"symbol": df["SYMBOL"].str.strip(), "series": df["SERIES"].str.strip()})
    out["event_time"] = to_ist(day)
    out["available_time"] = to_ist(day + pd.Timedelta(hours=REPORT_HOUR_IST))
    for source, name in _COLUMNS.items():
        out[name] = pd.to_numeric(df[source].str.strip(), errors="coerce")   # "-" means not reported
    bad = (out[["open", "high", "low", "close"]] <= 0).any(axis=1) | out[["open", "high", "low", "close"]].isna().any(axis=1) | (out.high < out.low)
    return out[~bad][COLUMNS].reset_index(drop=True)


def merge_year(store: Path, rows: pd.DataFrame) -> None:
    """Add rows to ``<year>.parquet``; a (symbol, series, date) already stored is replaced, so reruns add nothing."""
    store.mkdir(parents=True, exist_ok=True)
    for year, group in rows.groupby(rows.event_time.dt.year):
        path = store / f"{year}.parquet"
        if path.exists():
            group = pd.concat([pd.read_parquet(path), group], ignore_index=True)
        group = group.drop_duplicates(["symbol", "series", "event_time"], keep="last").sort_values(["symbol", "event_time"])
        tmp = path.with_suffix(".tmp")
        group.to_parquet(tmp, index=False, compression="zstd")
        tmp.replace(path)


def done_dates(store: Path) -> set[str]:
    """Dates that need no new request: stored, or confirmed to have no file."""
    have = set()
    for path in store.glob("*.parquet"):
        have |= set(pd.read_parquet(path, columns=["event_time"]).event_time.dt.strftime("%Y-%m-%d").unique())
    none = store / "no_session.json"
    return have | (set(json.loads(none.read_text())) if none.exists() else set())


def load(store: Path, start: str | None = None) -> pd.DataFrame:
    frames = [pd.read_parquet(p) for p in sorted(store.glob("*.parquet")) if start is None or int(p.stem) >= int(start[:4])]
    df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLUMNS)
    return df if start is None or df.empty else df[df.event_time >= to_ist(pd.Timestamp(start))]
