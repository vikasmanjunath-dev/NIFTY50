"""One stock's page."""
from datetime import date

import numpy as np
import pandas as pd
from fastapi import HTTPException

from nifty_analyser.data import index_membership
from nifty_analyser.ops.listing import short_history
from nifty_analyser.data.adjust import factor
from nifty_analyser.data.instrument_master import get_instrument, ingestible_instrument_ids
from nifty_analyser.ops import company, filing_tags
from nifty_analyser.ops.vol_forecast import grade
from nifty_analyser.ops.routes.common import DISCLAIMER, _json


class StockPages:
    def track_record(self, iid: str) -> dict:
        """Past walk-forward forecasts of volatility beside what then happened (both yearly), per horizon."""
        out = {}
        for h in ("5", "20"):
            d = self._backtest(h)
            if d is None:
                continue
            d = d[d.instrument_id == iid].sort_values("event_time").tail(250)
            if len(d) < 30:
                continue
            yearly = np.sqrt(252 / int(h))
            out[h] = {"dates": [str(t)[:10] for t in d.event_time], "forecast": [round(float(v), 4) for v in np.exp(d.r) * yearly],
                      "actual": [round(float(v), 4) for v in np.exp(d.lv) * yearly]}
        return out

    def forward(self, iid: str, bars: pd.DataFrame) -> list[dict]:
        """Every forecast saved for this stock before its outcome, graded once the horizon has fully passed."""
        entries = self._ledger()
        if not entries:
            return []
        close = bars[bars.quality_flag != "FAIL"].sort_values("event_time")
        days, prices = close.event_time.dt.strftime("%Y-%m-%d").to_numpy(), close.close.to_numpy(float)
        out = []
        for e in entries:
            if e["kind"] != "vol_forecast":
                continue
            p = e["payload"]
            f = next((f for f in p["forecasts"] if f["instrument_id"] == iid), None)
            if f is None:
                continue
            h = p["horizon_days"]
            state, value = grade(days, prices, p["date"], h, f)
            above, inside = value if state == "graded" else (None, None)
            out.append({"date": p["date"], "horizon": h, "prob": f["prob"], "above_usual": above, "inside_range": inside,
                        "days_left": {"graded": 0, "pending": value, "missing": None}[state]})
        return out[::-1][:20]

    def peers(self, iid: str, blocks: dict) -> dict:
        """Average chance across the other stocks of the same sector, per horizon."""
        sector = get_instrument(iid).sector
        out = {}
        for horizon, block in blocks.items():
            others = [f["prob_above_usual"] for i, f in block["forecasts"].items() if i != iid and get_instrument(i).sector == sector]
            if others:
                out[horizon] = {"sector_average": round(float(np.mean(others)), 4), "stocks": len(others)}
        return out

    def results_moves(self, iid: str, bars: pd.DataFrame, last: int = 8) -> dict | None:
        """Absolute price change from the close before each past results meeting to the close after it (two sessions, because
        results often arrive after the close), beside the typical two-session change."""
        m = self._parquet("board_meetings.parquet")
        if m is None:
            return None
        close = bars[bars.quality_flag != "FAIL"].sort_values("event_time")
        days, prices = close.event_time.dt.strftime("%Y-%m-%d").to_numpy(), close.close.to_numpy(float)
        if len(prices) < 60:
            return None
        events = []
        for day in sorted(m[(m.instrument_id == iid) & m.is_results].meeting_date.dt.strftime("%Y-%m-%d").unique(), reverse=True):
            i = int(np.searchsorted(days, day))  # first session on or after the meeting
            if 0 < i < len(prices) - 1:
                events.append({"date": day, "move": round(float(prices[i + 1] / prices[i - 1] - 1), 4)})
            if len(events) == last:
                break
        if not events:
            return None
        usual = np.abs(prices[2:] / prices[:-2] - 1)[-250:]
        return {"events": events, "typical_results": round(float(np.median([abs(e["move"]) for e in events])), 4),
                "typical_any": round(float(np.median(usual)), 4)}

    def unusual(self, bars: pd.DataFrame) -> dict | None:
        """Yearly volatility over the last 20 days, ranked against every 20-day window of the past five years."""
        close = bars[bars.quality_flag != "FAIL"].sort_values("event_time")
        series = (np.log(close.set_index("event_time").close).diff().rolling(20).std() * np.sqrt(252)).dropna().tail(1250)
        if len(series) < 250:
            return None
        recent = series.tail(250)
        return {"now": round(float(series.iloc[-1]), 4), "rank": round(float((series <= series.iloc[-1]).mean()), 3), "windows": int(len(series)),
                "history": [[str(t)[:10], round(float(x), 4)] for t, x in recent.items()]}

    def next_range(self, iid: str) -> dict | None:
        """Tomorrow's high-low spread band; withheld with the same rules as other forecasts."""
        latest = _json(self.processed / "range_latest.json")
        if not latest or self.forecasts()[0] != "OK" or iid not in latest["forecasts"]:
            return None
        if (self.ctx.now_fn().date() - date.fromisoformat(latest["data_date"])).days > self.ctx.stale_days:
            return None
        return {**latest["forecasts"][iid], "data_date": latest["data_date"], "score": latest["score"]}

    def time_of_day(self, iid: str) -> dict | None:
        """When in the day this stock has usually moved (descriptive, from a minute dataset that updates about monthly)."""
        frame = self._parquet("intraday/time_of_day.parquet")
        if frame is None:
            return None
        g = frame[frame.symbol == get_instrument(iid).symbol].sort_values("bucket")
        if g.empty:
            return None
        start = [9 * 60 + 15 + 30 * int(b) for b in g.bucket]
        return {"days": int(g.days.iloc[0]), "buckets": [[f"{m // 60:02d}:{m % 60:02d}", round(float(s), 4)] for m, s in zip(start, g.share)]}

    def stock(self, iid):
        # exact ids only: the cache path sanitiser maps look-alikes ("nse:infy", "NSE_INFY") onto real files
        if iid not in ingestible_instrument_ids() or not self._path(iid).exists():
            raise HTTPException(404, "unknown instrument")
        bars = self._load(iid)
        bars = bars[bars.quality_flag != "FAIL"].tail(260)
        status, blocks = self.forecasts()
        inst = get_instrument(iid)
        out = {"id": iid, "symbol": inst.symbol, "sector": getattr(inst, "sector", None), "status": status,
               "prices": [[str(t.date()), round(float(c), 2)] for t, c in zip(bars.event_time, bars.close)],
               "overnight_gaps": overnight_gaps(bars), "price_notes": self.price_notes_for(iid), "next_range": self.next_range(iid), "time_of_day": self.time_of_day(iid),
               "forecasts": {h: {**b["forecasts"][iid], "data_date": b["data_date"]} for h, b in blocks.items() if iid in b["forecasts"]},
               "meetings": [], "record": self.track_record(iid), "forward": self.forward(iid, self._bars(iid)), "results_moves": self.results_moves(iid, self._bars(iid)), "unusual": self.unusual(self._bars(iid)),
               "peers": self.peers(iid, blocks), "range_held": {h: r["coverage_90"] for h, r in (self.replay() or {}).items()}, "filings": filing_tags.tag(self.filings(instrument=iid, limit=8), self._classifier()), "disclaimer": DISCLAIMER}
        if status == "HALTED":      # a forecast still waiting for its outcome is a live forecast: hidden with the others
            out["forward_hidden"] = sum(x["above_usual"] is None for x in out["forward"])
            out["forward"] = [x for x in out["forward"] if x["above_usual"] is not None]
        out["limit_days"] = company.limit_count(self.limit_table(), inst.symbol, self.ctx.now_fn())
        out["index_history"] = index_membership.history(inst.symbol, self.ctx.now_fn(), inst.aliases)
        out["actions_missing"] = self.actions() is None
        out["promises"] = _json(self.processed / "kept_promises.json")
        out["short_history"] = short_history(self.raw, self.processed, inst.symbol)
        out["quality"] = self.quality(iid, bars)
        table = self.results()
        out["results"] = company.quarter_history(table, iid)
        out["results_summary"] = company.results_summary(out["results"])
        out["results_old"] = iid in company.behind_on_results(table, self.ctx.now_fn())
        out["delivery"] = company.delivery_summary(self._parquet("delivery_nifty50.parquet"), iid, self.ctx.now_fn())
        meetings = self._parquet("board_meetings.parquet")
        if meetings is not None:
            m = meetings[meetings.instrument_id == iid].sort_values("meeting_date").drop_duplicates("meeting_date").tail(5)
            out["meetings"] = [{"date": str(r.meeting_date.date()), "results": bool(r.is_results)} for r in m.itertuples()][::-1]
        return out

    def limit_table(self):
        """The Nifty 500 daily table (a processed file, so not read by _parquet); None when not built or mid-write."""
        try:
            return pd.read_parquet(self.processed / "m500_days.parquet", columns=["symbol", "event_time", "limit_day"])
        except (OSError, ValueError):
            return None

    def actions(self) -> list | None:
        """NSE corporate actions; None when the file is missing or unreadable, which is not the same as no actions."""
        actions = _json(self.raw / "corporate_actions.json")
        if isinstance(actions, dict):
            actions = next((v for v in actions.values() if isinstance(v, list)), [])
        return actions

    def quality(self, iid: str, bars: pd.DataFrame) -> dict:
        """What is known to be wrong or absent in the prices shown: sessions the index has and this stock does not, and
        very large one-day changes kept out of measures because no source confirms them (data/processed/suspect500.csv)."""
        def days(frame):
            return pd.to_datetime(frame.event_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
        mine = days(bars)
        if mine.empty:
            return {"last_bar": None, "missing": [], "unverified": []}
        index = self._parquet("NSE_NIFTY50_INDEX.parquet")
        missing = [] if index is None else sorted(set(d for d in days(index) if d >= mine.min()) - set(mine))
        return {"last_bar": mine.max(), "missing": missing, "unverified": unverified_moves(self.processed, get_instrument(iid).symbol, mine.min())}

    def price_notes_for(self, iid: str) -> list[dict]:
        """The last five years of dividends, bonuses and splits, ex-date up to today (later ones are on the calendar)."""
        stock, today = get_instrument(iid), self.ctx.now_fn().date()
        return price_notes(self.actions(), (stock.symbol, *stock.aliases), str((pd.Timestamp(today) - pd.DateOffset(years=5)).date()), str(today))


def unverified_moves(processed, symbol: str, first: str) -> list[dict]:
    """This symbol's quarantined days from `first` on; an absent or unreadable list reads as none on file."""
    try:
        frame = pd.read_csv(processed / "suspect500.csv", usecols=["symbol", "event_time", "ret"])
    except (OSError, ValueError):
        return []
    frame = frame[(frame.symbol == symbol) & (frame.event_time.astype(str).str[:10] >= first)]
    return [{"date": str(r.event_time)[:10], "ret": float(r.ret)} for r in frame.itertuples()]


def overnight_gaps(bars: pd.DataFrame, sessions: int = 250) -> list[float]:
    """Size of each opening gap against the previous close, past year, smallest first."""
    if "open" not in bars:
        return []
    gap = (bars.open / bars.close.shift(1) - 1).abs().tail(sessions).dropna()
    return sorted(round(float(x), 4) for x in gap)


def price_notes(actions, symbols: tuple, first: str, last: str) -> list[dict]:
    """Dividends, bonuses and splits with an ex-date inside the plotted prices, newest first."""
    out = {}
    for a in actions or []:
        if (a.get("symbol") or "").strip() not in symbols:      # first: parsing 16,000 dates took half a second a page
            continue
        day = pd.to_datetime(a.get("exDate"), format="%d-%b-%Y", errors="coerce")
        subject = " ".join((a.get("subject") or "").split())
        if pd.notna(day) and first <= str(day.date()) <= last:
            if factor(subject) or "dividend" in subject.lower():
                out[(str(day.date()), subject.lower())] = {"date": str(day.date()), "note": subject}
    return [out[k] for k in sorted(out, reverse=True)]
