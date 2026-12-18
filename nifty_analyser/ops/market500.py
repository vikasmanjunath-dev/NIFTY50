"""Read-only data for the Nifty 500 pages (T-146 to T-149). Describes moves; never gives a cause or a direction call (R-09, R-17)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import HTTPException

from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR

PAGE = 50
SORTS = ("symbol", "ret", "surprise", "rel_volume", "own_part", "dist_52w_high", "delivery_pct")
WARNING = {"large": None, "mid": "Mid-cap stocks can move faster and trade less than large ones.",
           "small": "Small-cap stocks trade thinly and can hit price limits, so a day's range can understate what the stock would have moved."}


def _num(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else (float(x) if isinstance(x, (np.floating, float)) else x)


class Market500:
    def __init__(self, processed: Path = DATA_PROCESSED_DIR, raw: Path = DATA_RAW_DIR):
        self.processed, self.raw = Path(processed), Path(raw)

    def _days(self) -> pd.DataFrame:
        path = self.processed / "m500_days.parquet"
        if not path.exists():
            raise HTTPException(503, "Nifty 500 data not built yet (scripts/build_m500.py)")
        return pd.read_parquet(path)

    def _forecast(self) -> dict:
        path = self.processed / "m500_forecast.json"
        try:
            return json.loads(path.read_text()) if path.exists() else {}
        except (json.JSONDecodeError, UnicodeDecodeError):   # caught mid-write: the page then simply has no forecast
            return {}

    @staticmethod
    def _row(r) -> dict:
        keys = ("symbol", "segment", "sector", "close", "ret", "market_part", "sector_part", "own_part", "gap", "intraday", "surprise", "rel_volume",
                "rel_trades", "close_vs_vwap", "delivery_pct", "delivery_vs_usual", "dist_52w_high", "dist_52w_low", "limit_day")
        return {k: (bool(r[k]) if k == "limit_day" else _num(r[k])) if k not in ("symbol", "segment", "sector") else r[k] for k in keys}

    def day(self) -> dict:
        d = self._days()
        last = d.event_time.max()
        today = d[(d.event_time == last) & d.in_universe.fillna(False).astype(bool) & ~d.suspect.fillna(False).astype(bool)]
        breadth = pd.read_parquet(self.processed / "m500_breadth.parquet")
        seg = breadth[breadth.event_time == last]
        top = lambda s, n=8, asc=False: [self._row(r) for _, r in s.sort_values("ret", ascending=asc).head(n).iterrows()]
        unusual = today[today.surprise.abs() >= 3].assign(_a=lambda f: f.surprise.abs()).sort_values("_a", ascending=False).head(25)
        meetings = self._meetings(str(last.date()))
        filings = self._filings(str(last.date()))
        rows = []
        for _, r in unusual.iterrows():
            row = self._row(r)
            row["text"] = (f"{r.symbol} moved {r.ret * 100:+.1f}%, {abs(r.surprise):.1f} times its usual daily move"
                           + (f", on {r.rel_volume:.1f} times its usual volume" if np.isfinite(r.rel_volume) else "") + ".")
            row["board_meeting"] = r.symbol in meetings
            row["filings"] = filings.get(r.symbol, [])[:4]
            rows.append(row)
        age = (pd.Timestamp.now(tz="Asia/Kolkata").normalize() - last.normalize()).days
        return {"date": str(last.date()), "age_days": age, "counted": len(today), "tracked": int((d.event_time == last).sum()), "segments": json.loads(seg.drop(columns="event_time").to_json(orient="records")),
                "history": json.loads(breadth[breadth.segment.notna()].assign(date=lambda f: f.event_time.dt.strftime("%Y-%m-%d"))
                                      [["date", "segment", "up", "down", "stocks", "median_ret", "dispersion"]].to_json(orient="records")),
                "gainers": top(today), "losers": top(today, asc=True), "unusual": rows,
                "note": "Descriptions of what happened. Filings and board meetings are listed when they fall on the same day; being listed does not mean they moved the price."}

    def _filings(self, date: str) -> dict[str, list[str]]:
        """Filing categories published that day, by symbol (the Nifty 50 from its own file, the rest from the 500 file)."""
        out: dict[str, list[str]] = {}
        for name in ("announcements500.parquet", "announcements_nifty50.parquet"):
            path = self.raw / name
            if path.exists():
                col = "event_time" if name.startswith("announcements500") else "available_time"
                f = pd.read_parquet(path, columns=["instrument_id", col, "category"])
                f = f[pd.to_datetime(f[col], utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d") == date]
                for iid, cat in zip(f.instrument_id, f.category):
                    cats = out.setdefault(iid.split(":")[-1], [])
                    if cat not in cats:
                        cats.append(cat)
        return out

    def _meetings(self, date: str) -> set[str]:
        out = set()
        for name in ("board_meetings500.parquet", "board_meetings.parquet"):
            path = self.raw / name
            if path.exists():
                m = pd.read_parquet(path, columns=["instrument_id", "meeting_date"])
                out |= {i.split(":")[-1] for i in m[m.meeting_date.dt.strftime("%Y-%m-%d") == date].instrument_id}
        return out

    def stock(self, symbol: str) -> dict:
        d = self._days()
        s = d[d.symbol == symbol.upper()].sort_values("event_time")
        if s.empty:
            raise HTTPException(404, "not an index stock")
        latest = s.iloc[-1]
        forecast = self._forecast().get("stocks", {}).get(symbol.upper())
        return {"symbol": latest.symbol, "segment": latest.segment, "sector": latest.sector, "date": str(latest.event_time.date()),
                "latest": self._row(latest), "warning": WARNING.get(latest.segment), "forecast": forecast,
                "series": [{"date": str(r.event_time.date()), "close": _num(r.close), "ret": _num(r.ret), "rel_volume": _num(r.rel_volume),
                            "own_part": _num(r.own_part)} for r in s.tail(60).itertuples()]}

    def screen(self, segment: str | None = None, sector: str | None = None, sort: str = "surprise", desc: bool = True, page: int = 0,
               csv: bool = False):
        if sort not in SORTS:
            raise HTTPException(400, f"sort must be one of {SORTS}")
        if segment and segment not in WARNING:
            raise HTTPException(400, f"segment must be one of {tuple(WARNING)}")
        if not isinstance(page, int) or page < 0:
            raise HTTPException(422, "page must be 0 or more")
        every = self._days()
        d = every[every.event_time == every.event_time.max()]
        d = d[d.in_universe.fillna(False).astype(bool) & ~d.suspect.fillna(False).astype(bool)]
        if segment:
            d = d[d.segment == segment]
        if sector:
            d = d[d.sector == sector]
        key = d[sort].abs() if sort in ("surprise", "own_part") else d[sort]
        d = d.assign(_k=key).sort_values("_k", ascending=(sort == "symbol") or not desc, na_position="last")
        rows = [self._row(r) for _, r in d.iterrows()]
        if csv:
            return rows
        return {"total": len(rows), "page": page, "page_size": PAGE, "rows": rows[page * PAGE:(page + 1) * PAGE],
                "sectors": sorted(every.sector.dropna().unique())}
