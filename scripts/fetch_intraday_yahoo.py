"""Fetch intraday bars for every Nifty 500 stock from Yahoo Finance (via yfinance) into monthly Parquet files (T-163, D-011, D-012).

Unofficial source, personal and local use only (D-014, R-19). Keeps completed bars only (R-21), drops rows with an impossible OHLC,
and merges on (symbol, event_time) so a rerun changes nothing. Yahoo serves 1m for ~7 days, 5m and 15m for ~60 days: run it daily to
build history. Run: python3 scripts/fetch_intraday_yahoo.py --interval 5m --period 60d"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nifty_analyser.data.timestamps import write_parquet_atomic
from nifty_analyser.ops.refresh import single_instance
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR

OUT = DATA_RAW_DIR / "intraday_bars"
MINUTES = {"1m": 1, "5m": 5, "15m": 15}
COLS = ["symbol", "event_time", "open", "high", "low", "close", "volume"]


def complete_only(df: pd.DataFrame, interval: str, now: pd.Timestamp) -> pd.DataFrame:
    """A bar stamped at its start is complete once start + interval has passed."""
    return df[df.event_time + pd.Timedelta(minutes=MINUTES[interval]) <= now]


def clean(df: pd.DataFrame) -> pd.DataFrame:
    ok = (df[["open", "high", "low", "close"]] > 0).all(axis=1) & (df.high >= df[["open", "close", "low"]].max(axis=1)) \
        & (df.low <= df[["open", "close", "high"]].min(axis=1)) & (df.volume >= 0)
    return df[ok]


def normalise(raw: pd.DataFrame, symbol: str) -> pd.DataFrame:
    x = raw.dropna(subset=["Open", "High", "Low", "Close"]).rename(columns=str.lower)
    x = x.reset_index().rename(columns={x.index.name or "index": "event_time", "Datetime": "event_time", "Date": "event_time"})
    x["event_time"] = pd.to_datetime(x.event_time).dt.tz_convert("Asia/Kolkata")
    x["symbol"] = symbol
    x["volume"] = x.volume.fillna(0).astype("int64")
    return x[COLS]


def download(symbols: list[str], interval: str, period: str, pause: float = 1.0, chunk: int = 100) -> pd.DataFrame:
    import yfinance as yf
    frames = []
    for i in range(0, len(symbols), chunk):
        part = symbols[i:i + chunk]
        d = yf.download([s + ".NS" for s in part], period=period, interval=interval, group_by="ticker", progress=False, threads=True, auto_adjust=False)
        for s in part:
            try:
                x = d[s + ".NS"]
            except KeyError:
                continue
            if len(x.dropna(how="all")):
                frames.append(normalise(x, s))
        time.sleep(pause)
    # An empty reply (holiday, no network) must still be date-typed, or the completeness filter fails with a TypeError (B-97).
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(columns=COLS).astype({"event_time": "datetime64[ns, Asia/Kolkata]"})


def save(df: pd.DataFrame, interval: str, root: Path = OUT) -> dict[str, int]:
    """Merge into one file per calendar month; returns rows per month file after the merge."""
    written = {}
    for month, part in df.groupby(df.event_time.dt.strftime("%Y-%m")):
        path = root / f"interval={interval}" / f"{month}.parquet"
        path.parent.mkdir(parents=True, exist_ok=True)
        with single_instance(path.with_suffix(".lock"), wait=True):     # a second fetch must merge into this one's result, not over it
            if path.exists():
                part = pd.concat([pd.read_parquet(path), part], ignore_index=True)
            part = part.drop_duplicates(["symbol", "event_time"], keep="last").sort_values(["symbol", "event_time"])
            write_parquet_atomic(part, path)
        written[month] = len(part)
    return written


def symbols_500() -> list[str]:
    return sorted(pd.read_parquet(DATA_PROCESSED_DIR / "m500_days.parquet", columns=["symbol"]).symbol.unique())


def main(argv=None, fetch=download, now=None) -> dict:
    p = argparse.ArgumentParser()
    p.add_argument("--interval", choices=MINUTES, default="5m")
    p.add_argument("--period", default="60d")
    p.add_argument("--out", type=Path, default=OUT)
    a = p.parse_args(argv)
    now = now or pd.Timestamp.now(tz="Asia/Kolkata")
    syms = symbols_500()
    raw = fetch(syms, a.interval, a.period)
    got = clean(complete_only(raw, a.interval, now))
    months = save(got, a.interval, a.out)
    summary = {"interval": a.interval, "symbols_asked": len(syms), "symbols_got": int(got.symbol.nunique()), "rows_kept": len(got),
               "rows_dropped": len(raw) - len(got), "months": months}
    print(summary)
    return summary


if __name__ == "__main__":
    if not main()["symbols_got"]:
        sys.exit("no bars returned: no network, a rate limit, or no session in the period")        # the daily refresh must see a failed step
