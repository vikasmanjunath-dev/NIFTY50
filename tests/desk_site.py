"""A small made-up data folder for the desk card tests."""
import pandas as pd

from nifty_analyser.desk import Store

NOW = pd.Timestamp("2026-12-18 16:00", tz="Asia/Kolkata")


def stamp(s):
    return pd.Timestamp(s, tz="Asia/Kolkata")


def filing(n, symbol, at, category, text, url=None):
    return {"instrument_id": f"NSE:{symbol}", "doc_id": str(n), "available_time": stamp(at), "event_time": stamp(at), "category": category,
            "text": text, "attachment_url": url}


def site(tmp_path, filings=(), second=()):
    (tmp_path / "raw").mkdir()
    (tmp_path / "processed").mkdir()
    if filings:
        pd.DataFrame(list(filings)).to_parquet(tmp_path / "raw" / "announcements_nifty50.parquet")
    if second:      # the Nifty 500 feed has other column names and a different time unit
        d = pd.DataFrame(list(second))[["instrument_id", "doc_id", "event_time", "category", "text"]].rename(columns={"text": "headline"})
        d.assign(event_time=d.event_time.dt.as_unit("us")).to_parquet(tmp_path / "raw" / "announcements500.parquet")
    return Store(tmp_path / "processed", lambda: NOW)
