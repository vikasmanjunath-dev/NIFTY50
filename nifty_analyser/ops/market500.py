"""Read-only data for the Nifty 500 pages (T-146 to T-149). Describes moves; never gives a cause or a direction call (R-09, R-17)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import HTTPException

from nifty_analyser.features.calendar import is_stale, sessions_behind, stored_holidays
from nifty_analyser.ops.listing import short_history
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.ops.routes.common import current_symbol
from nifty_analyser.ops.routes.stock import unverified_moves
from nifty_analyser.ops.route_cache import cached

PAGE = 50
SORTS = ("symbol", "ret", "surprise", "rel_volume", "own_part", "dist_52w_high", "delivery_pct")
WARNING = {"large": None, "mid": "Mid-cap stocks can move faster and trade less than large ones.",
           "small": "Small-cap stocks trade thinly and can hit price limits, so a day's range can understate what the stock would have moved."}


def _num(x):
    return None if x is None or (isinstance(x, float) and not np.isfinite(x)) else (float(x) if isinstance(x, (np.floating, float)) else x)


UNVERIFIED_MOVE = 0.30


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

    @cached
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
        latest = d[d.event_time == last]
        unverified = int((latest.in_universe.fillna(False).astype(bool) & latest.suspect.fillna(False).astype(bool)).sum())
        return {"date": str(last.date()), "age_days": age, "stale": is_stale(sessions_behind(last.date(), pd.Timestamp.now(tz="Asia/Kolkata"), stored_holidays(self.processed / "holidays.txt"))), "counted": len(today), "tracked": len(latest), "unverified": unverified, "segments": json.loads(seg.drop(columns="event_time").to_json(orient="records")),
                "history": json.loads(breadth[breadth.segment.notna()].assign(date=lambda f: f.event_time.dt.strftime("%Y-%m-%d"))
                                      [["date", "segment", "up", "down", "stocks", "median_ret", "dispersion"]].to_json(orient="records")),
                "gainers": top(today), "losers": top(today, asc=True), "unusual": rows,
                "note": "Descriptions of what happened. Filings and board meetings are listed when they fall on the same day; being listed does not mean they moved the price."}

    def history(self, segment: str = "large") -> dict:
        """One row a week: advancers and spread averaged over its days, the median of the daily median moves, stock-days at a 52-week high or low."""
        if segment not in WARNING:
            raise HTTPException(400, f"segment must be one of {tuple(WARNING)}")
        path = self.processed / "m500_breadth.parquet"
        if not path.exists():
            raise HTTPException(503, "Nifty 500 data not built yet (scripts/build_m500.py)")
        b = pd.read_parquet(path)
        b = b[(b.segment == segment) & (b.stocks > 0)].sort_values("event_time")
        b = b.assign(share_up=b.up / b.stocks, week=b.event_time.dt.strftime("%G-%V"))
        weeks = b.groupby("week", sort=True).agg(last=("event_time", "max"), days=("event_time", "size"), stocks=("stocks", "last"), share_up=("share_up", "mean"),
                                                 median_ret=("median_ret", "median"), dispersion=("dispersion", "mean"), highs=("at_52w_high", "sum"), lows=("at_52w_low", "sum"))
        return {"segment": segment, "weeks": [{"week_to": str(r.last.date()), "days": int(r.days), "stocks": int(r.stocks), "share_up": _num(r.share_up),
                                               "median_ret": _num(r.median_ret), "dispersion": _num(r.dispersion), "highs": int(r.highs), "lows": int(r.lows)}
                                              for r in weeks.itertuples()]}

    def sectors(self) -> dict:
        """Per sector: median move and share of names up over 1, 5 and 20 sessions. A name needs a trusted price on every session of a window."""
        d = self._days()
        dates = sorted(d.event_time.unique())
        today = d[d.event_time == dates[-1]]
        names = today[today.in_universe.fillna(False).astype(bool) & today.sector.notna()][["symbol", "sector"]]
        spans = {}
        for n in (1, 5, 20):
            if len(dates) < n:
                continue
            w = d[d.event_time.isin(dates[-n:]) & d.symbol.isin(names.symbol)]
            w = w[w.ret.notna() & ~w.suspect.fillna(False).astype(bool)]
            g = w.assign(up=1 + w.ret).groupby("symbol").up.agg(["prod", "size"])
            spans[n] = g[g["size"] == n]["prod"] - 1
        rows = []
        for sector, group in names.groupby("sector"):
            row = {"sector": sector, "names": int(len(group)), "few": bool(len(group) < 5)}
            for n in (1, 5, 20):
                v = spans.get(n, pd.Series(dtype=float)).reindex(group.symbol).dropna()
                row.update({f"median_{n}": _num(v.median()) if len(v) else None, f"up_{n}": _num((v > 0).mean()) if len(v) else None, f"n_{n}": int(len(v))})
            rows.append(row)
        return {"date": str(pd.Timestamp(dates[-1]).date()), "rows": sorted(rows, key=lambda r: r["sector"])}

    def symbols(self) -> list[str]:
        d = self._days()
        return sorted(d[d.event_time == d.event_time.max()].symbol.unique().tolist())

    @cached
    def week(self) -> dict:
        """The seven days to the newest session: moves far outside a stock's usual size, results meetings held, and meetings
        announced for the seven days after. Descriptive only."""
        d = self._days()
        last = d.event_time.max()
        start = last - pd.Timedelta(days=6)
        w = d[(d.event_time >= start) & d.in_universe.fillna(False).astype(bool) & ~d.suspect.fillna(False).astype(bool) & (d.surprise.abs() >= 3)]
        w = w.assign(times=w.surprise.abs()).sort_values("times", ascending=False).drop_duplicates("symbol")
        breaks = [{"symbol": r.symbol, "date": str(r.event_time.date()), "ret": _num(r.ret), "times": _num(r.times)} for r in w.itertuples()]
        day = lambda t: t.strftime("%Y-%m-%d")
        held, ahead = self._meetings_between(day(start), day(last)), self._meetings_between(day(last + pd.Timedelta(days=1)), day(last + pd.Timedelta(days=7)))
        return {"from": day(start), "to": day(last), "breaks": breaks, "results": [m for m in held if m["results"]], "ahead": ahead}

    def _meetings_between(self, first: str, last: str) -> list[dict]:
        out = {}
        for name in ("board_meetings500.parquet", "board_meetings.parquet"):
            path = self.raw / name
            if path.exists():
                m = pd.read_parquet(path, columns=["instrument_id", "meeting_date", "is_results"])
                for r in m.assign(day=m.meeting_date.dt.strftime("%Y-%m-%d")).query("@first <= day <= @last").itertuples():
                    key = (current_symbol(r.instrument_id), r.day)
                    out[key] = out.get(key, False) or bool(r.is_results)
        return [{"symbol": s, "date": d, "results": v} for (s, d), v in sorted(out.items(), key=lambda kv: (kv[0][1], kv[0][0]))]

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
                    cats = out.setdefault(current_symbol(iid), [])
                    if cat not in cats:
                        cats.append(cat)
        return out

    def _meetings(self, date: str) -> set[str]:
        out = set()
        for name in ("board_meetings500.parquet", "board_meetings.parquet"):
            path = self.raw / name
            if path.exists():
                m = pd.read_parquet(path, columns=["instrument_id", "meeting_date"])
                out |= {current_symbol(i) for i in m[m.meeting_date.dt.strftime("%Y-%m-%d") == date].instrument_id}
        return out

    def usual_trading(self, amounts: dict[str, float]) -> dict:
        """Each amount as a share of the stock's median daily rupee turnover over its last 60 stored sessions (F-205).
        `amounts` is {symbol: rupees}; a symbol with no stored turnover is left out."""
        path = self.processed / "bars500.parquet"
        if not path.exists():
            raise HTTPException(503, "Nifty 500 data not built yet (scripts/build_bars500.py)")
        if not amounts:       # an empty name filter is an error in pyarrow
            return {"rows": []}
        bars = pd.read_parquet(path, columns=["symbol", "event_time", "turnover_lacs"], filters=[("symbol", "in", list(amounts))])
        rows = []
        for symbol, rupees in amounts.items():
            s = bars[bars.symbol == symbol].sort_values("event_time").tail(60)
            usual = float(s.turnover_lacs.median()) * 1e5 if len(s) else 0.0
            if usual > 0:
                rows.append({"symbol": symbol, "rupees": rupees, "median_turnover": usual, "share": rupees / usual,
                             "sessions": int(s.turnover_lacs.count()), "to": str(s.event_time.iloc[-1].date())})
        return {"rows": rows}

    def stock(self, symbol: str) -> dict:
        d = self._days()
        s = d[d.symbol == symbol.upper()].sort_values("event_time")
        if s.empty:
            raise HTTPException(404, "not an index stock")
        latest = s.iloc[-1]
        saved = self._forecast()
        forecast = saved.get("stocks", {}).get(symbol.upper())
        return {"short_history": short_history(self.raw, self.processed, latest.symbol), "symbol": latest.symbol, "segment": latest.segment, "sector": latest.sector, "date": str(latest.event_time.date()),
                "latest": self._row(latest), "unverified_days": unverified_moves(self.processed, latest.symbol, str(s.event_time.min().date())), "warning": WARNING.get(latest.segment), "forecast": forecast, "forecast_date": saved.get("date"),
                "series": [{"date": str(r.event_time.date()), "close": _num(r.close), "ret": _num(r.ret), "rel_volume": _num(r.rel_volume),
                            "own_part": _num(r.own_part)} for r in s.tail(60).itertuples()]}

    @cached
    def brief(self, top: int = 15) -> dict:
        """Before-the-open brief from the last session: names whose own move or volume stood out, with their usual day range and volume
        (median of the previous 20 sessions with the quartile spread and n) and whether a board meeting is announced on any date up to the next session.
        Descriptive only: it names what already happened and what a usual day looks like, never a cause or a direction (R-18)."""
        from nifty_analyser.features.intraday_play import in_play

        d = self._days()
        last = d.event_time.max()
        today = d[(d.event_time == last) & d.segment.notna()].copy()
        # robust z of log relative volume: how unusual the day's volume was against the same day's other names
        lv = np.log(today.rel_volume.where(today.rel_volume > 0))
        mad = (lv - lv.median()).abs().median() * 1.4826
        today["volume_z"] = (lv - lv.median()) / mad if mad and mad > 0 else np.nan
        # a move this large with no price-limit usually means a split, bonus or demerger the data does not know yet (B-81): list it apart, never as "in play"
        odd = today[(today.ret.abs() >= UNVERIFIED_MOVE) & ~today.limit_day.astype(bool)]
        snap = today.drop(index=odd.index)[["symbol", "sector", "ret", "volume_z"]]
        play = in_play(snap, top=top)
        hist = d[(d.event_time < last) & d.segment.notna()].sort_values(["symbol", "event_time"]).groupby("symbol").tail(20)
        hist = hist.assign(rng=(hist.high - hist.low) / hist.close)
        q = hist.groupby("symbol").agg(n=("rng", "size"), r25=("rng", lambda x: x.quantile(0.25)), r50=("rng", "median"), r75=("rng", lambda x: x.quantile(0.75)),
                                       v25=("volume", lambda x: x.quantile(0.25)), v50=("volume", "median"), v75=("volume", lambda x: x.quantile(0.75)))
        # the next session skips listed holidays; boards also meet on closed days, so every date up to it counts
        closed = stored_holidays(self.processed / "holidays.txt")
        day_after = pd.Timestamp(last.date()) + pd.Timedelta(days=1)
        session = day_after
        while session.weekday() >= 5 or str(session.date()) in closed:
            session += pd.Timedelta(days=1)
        next_day = session.strftime("%Y-%m-%d")
        meet = {m["symbol"]: m["date"] for m in reversed(self._meetings_between(day_after.strftime("%Y-%m-%d"), next_day))}
        seg = today.set_index("symbol")

        def rows(items):
            out = []
            for r in items:
                u = q.loc[r["symbol"]] if r["symbol"] in q.index else None
                out.append({**{k: r[k] for k in ("symbol", "sector", "ret", "own", "volume_z")}, "segment": seg.segment.get(r["symbol"]),
                            "limit_day": bool(seg.limit_day.get(r["symbol"], False)), "meeting_next_day": r["symbol"] in meet, "meeting_on": meet.get(r["symbol"]),
                            "usual_range": None if u is None else {"median": _num(u.r50), "low": _num(u.r25), "high": _num(u.r75), "n": int(u.n)},
                            "usual_volume": None if u is None else {"median": _num(u.v50), "low": _num(u.v25), "high": _num(u.v75), "n": int(u.n)}})
            return out
        return {"date": str(last.date()), "next_weekday": next_day, "names": int(len(today)), "in_play": rows(play["in_play"][:top]),
                "leaders": rows(play["leaders"][:5]), "laggards": rows(play["laggards"][:5]),
                "unverified": [{"symbol": r.symbol, "ret": _num(r.ret)} for r in odd.itertuples()],
                "note": "Names that stood out on the last session, with what a usual day looks like for each (median of the previous 20 sessions, quartiles in brackets). "
                        "Nothing here says which way a price will move. Not investment advice."}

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
