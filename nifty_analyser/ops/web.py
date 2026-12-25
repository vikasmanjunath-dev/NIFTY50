"""Read-only JSON for the web app, plus the static files. All data comes from files the pipeline already writes.
Forecasts are withheld while the kill switch is tripped or when they are stale."""
import csv
import io
import json
import threading
import zipfile
from datetime import date
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd
from fastapi import Body, FastAPI, Header, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, REPORTS_DIR
from nifty_analyser.data.adjust import factor
from nifty_analyser.features.calendar import events
from nifty_analyser.data.ingest import cache_path, load_cached
from nifty_analyser.data.instrument_master import NIFTY50, get_instrument, ingestible_instrument_ids
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.ops import anomalies, company, filing_tags, holdings, usage, wipe
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.intraday_api import Intraday500
from nifty_analyser.ops.market500 import Market500
from nifty_analyser.ops.refresh import Refresher
from nifty_analyser.ops.runlog import missed_days, recent_runs
from nifty_analyser.ops.vol_forecast import grade, graded_rows, is_late, score

WEB_DIR = Path(__file__).resolve().parents[1] / "web"
DISCLAIMER = "Forecasts the size of price moves, not their direction. Research output, not investment advice."


def _csv(rows: list[dict]) -> str:
    """RFC 4180 quoting; text that starts like a formula is prefixed with an apostrophe so spreadsheets show it as text."""
    cols = list(rows[0]) if rows else []
    cell = lambda v: "" if v is None else ("'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r") else v)
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(cols)
    writer.writerows([cell(r[c]) for c in cols] for r in rows)
    return out.getvalue()


def _json(path: Path):
    """None if absent or unreadable (e.g. caught mid-write): pages then say there is no data instead of failing."""
    try:
        return json.loads(path.read_text()) if path.exists() else None
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def withheld(ctx, data_date: str | None) -> str | None:
    """"HALTED" or "STALE" when a forecast made from data of `data_date` must not be shown, else None."""
    if ctx.killswitch.manual().get("tripped"):
        return "HALTED"
    if data_date and (ctx.now_fn().date() - date.fromisoformat(data_date)).days > ctx.stale_days:
        return "STALE"
    return None


class WebData:
    def __init__(self, ctx, processed=DATA_PROCESSED_DIR, raw=DATA_RAW_DIR, reports=REPORTS_DIR):
        self.ctx, self.processed, self.raw, self.reports = ctx, Path(processed), Path(raw), Path(reports)
        self._cache: dict = {}

    def _parquet(self, name):
        path = self.raw / name
        if not path.exists():
            return None
        stamp = path.stat().st_mtime
        if self._cache.get(name, (None,))[0] != stamp:
            try:
                self._cache[name] = (stamp, pd.read_parquet(path))
            except Exception:  # noqa: BLE001  (a refresh may be rewriting it: keep serving the last good copy)
                return self._cache[name][1] if name in self._cache else None
        return self._cache[name][1]

    def _bars(self, iid: str) -> pd.DataFrame:
        stamp = cache_path(iid).stat().st_mtime if cache_path(iid).exists() else None
        if self._cache.get(("bars", iid), (None,))[0] != stamp or stamp is None:
            self._cache[("bars", iid)] = (stamp, load_cached(iid))
        return self._cache[("bars", iid)][1]

    def _ledger(self) -> list[dict]:
        path = self.processed / "vol_ledger.jsonl"
        if not path.exists():
            return []
        stamp = (path.stat().st_mtime_ns, path.stat().st_size)
        if self._cache.get("ledger", (None,))[0] != stamp:
            self._cache["ledger"] = (stamp, AuditLog(path).read())
        return self._cache["ledger"][1]

    def forecasts(self):
        """(status, {horizon: block}); blocks are empty unless status is OK."""
        latest = _json(self.processed / "volatility_latest.json")
        if self.ctx.killswitch.manual().get("tripped"):
            return "HALTED", {}
        if not latest:
            return "NO_DATA", {}
        age = (self.ctx.now_fn().date() - date.fromisoformat(max(b["data_date"] for b in latest.values()))).days
        return ("STALE", {}) if age > self.ctx.stale_days else ("OK", latest)

    def results(self) -> pd.DataFrame:
        return company.results_table([(self._parquet("fundamentals_nifty50.parquet"), 1.0),
                                      (self._parquet("insurance_fundamentals_nifty50.parquet"), 1e5)], self.ctx.now_fn())

    def flows(self) -> list[dict]:
        return company.flow_summary({"Foreign institutions": self._parquet("fii_flow_nifty50.parquet"),
                                     "Domestic institutions": self._parquet("dii_flow_nifty50.parquet")}, self.ctx.now_fn())

    def overview(self):
        status, blocks = self.forecasts()
        rows = {}
        for horizon, block in blocks.items():
            for iid, f in block["forecasts"].items():
                inst = get_instrument(iid)
                rows.setdefault(iid, {"id": iid, "symbol": inst.symbol, "sector": getattr(inst, "sector", None)})[f"h{horizon}"] = f
        return {"status": status, "data_date": max((b["data_date"] for b in blocks.values()), default=None),
                "rows": list(rows.values()),
                "age_days": (self.ctx.now_fn().date() - date.fromisoformat(max(b["data_date"] for b in blocks.values()))).days if blocks else None,
                "upcoming": self.upcoming(set(rows)), "meetings_on_file": self._parquet("board_meetings.parquet") is not None, "market": self.market(), "flows": self.flows(),
                "reported": [{**r, "symbol": get_instrument(r["id"]).symbol}
                             for r in company.reported_recently(self.results(), set(rows), self.ctx.now_fn())], "changes": self.changes(blocks), "disclaimer": DISCLAIMER}

    def changes(self, blocks: dict, top: int = 6) -> dict:
        """Largest moves in each chance since the previous recorded forecast date (from the forward ledger)."""
        entries = [e["payload"] for e in self._ledger() if e["kind"] == "vol_forecast"]
        out = {}
        for horizon, block in blocks.items():
            older = [p for p in entries if str(p["horizon_days"]) == horizon and p["date"] < block["data_date"]]
            if not older:
                continue
            previous = max(older, key=lambda p: p["date"])
            before = {f["instrument_id"]: f["prob"] for f in previous["forecasts"]}
            moves = [{"id": i, "symbol": get_instrument(i).symbol, "now": f["prob_above_usual"], "before": before[i]}
                     for i, f in block["forecasts"].items() if i in before and abs(f["prob_above_usual"] - before[i]) >= 0.02]
            out[horizon] = {"since": previous["date"], "rows": sorted(moves, key=lambda m: -abs(m["now"] - m["before"]))[:top]}
        return out

    def upcoming(self, ids: set, days: int = 30) -> list[dict]:
        """Announced meetings from today onward, for the stocks shown; only intimations already published."""
        m = self._parquet("board_meetings.parquet")
        if m is None or not ids:
            return []
        now = self.ctx.now_fn()
        today = now.normalize()
        m = m[m.instrument_id.isin(ids) & (m.available_time <= now) & (m.meeting_date >= today) & (m.meeting_date <= today + pd.Timedelta(days=days))]
        m = m.sort_values(["meeting_date", "is_results"], ascending=[True, False]).drop_duplicates(["instrument_id", "meeting_date"])
        return [{"id": r.instrument_id, "symbol": get_instrument(r.instrument_id).symbol, "date": str(r.meeting_date.date()),
                 "results": bool(r.is_results)} for r in m.itertuples()]

    def _backtest(self, horizon: str):
        path = self.processed / f"vol_oos_h{horizon}.parquet"
        return pd.read_parquet(path) if path.exists() else None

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

    def reliability(self) -> dict:
        """When the model said x%, how often did volatility actually come out above usual?"""
        out = {}
        for h in ("5", "20"):
            d = self._backtest(h)
            if d is None:
                continue
            bins = np.clip((d.p * 5).astype(int), 0, 4)
            out[h] = [{"said": round(float(g.p.mean()), 3), "happened": round(float(g.y.mean()), 3), "n": int(len(g))}
                      for _, g in d.groupby(bins) if len(g) >= 100]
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

    def market(self) -> dict | None:
        """India VIX now, its rank within the past year, and the year's path. Measured history, not a forecast."""
        vix = self._parquet("macro_india_vix.parquet")
        if vix is None:
            return None
        v = vix[vix.available_time <= self.ctx.now_fn()].dropna(subset=["close"]).sort_values("event_time").tail(250)
        if len(v) < 60:
            return None
        now = float(v.close.iloc[-1])
        return {"vix": round(now, 2), "date": str(v.event_time.iloc[-1])[:10], "rank": round(float((v.close <= now).mean()), 3),
                "history": [[str(t)[:10], round(float(c), 2)] for t, c in zip(v.event_time, v.close)]}

    def unusual(self, bars: pd.DataFrame) -> dict | None:
        """Yearly volatility over the last 20 days, ranked against every 20-day window of the past five years."""
        close = bars[bars.quality_flag != "FAIL"].sort_values("event_time")
        series = (np.log(close.set_index("event_time").close).diff().rolling(20).std() * np.sqrt(252)).dropna().tail(1250)
        if len(series) < 250:
            return None
        recent = series.tail(250)
        return {"now": round(float(series.iloc[-1]), 4), "rank": round(float((series <= series.iloc[-1]).mean()), 3), "windows": int(len(series)),
                "history": [[str(t)[:10], round(float(x), 4)] for t, x in recent.items()]}

    def sector(self, name: str):
        """Stocks of one sector with their forecasts and the average past-year correlation between them."""
        status, blocks = self.forecasts()
        view = self.overview()
        rows = [r for r in view["rows"] if r["sector"] == name]
        if status == "OK" and not rows:
            raise HTTPException(404, "unknown sector")
        table = self.results()
        rows = [{**r, "results": next(iter(company.quarter_history(table, r["id"], 1)), None)} for r in rows]
        togetherness = None
        if len(rows) > 1:
            returns = {}
            for r in rows:
                bars = self._bars(r["id"])
                returns[r["id"]] = np.log(bars[bars.quality_flag != "FAIL"].set_index("event_time").close).diff().tail(250)
            corr = pd.DataFrame(returns).corr().to_numpy()
            togetherness = round(float(np.nanmean(corr[~np.eye(len(corr), dtype=bool)])), 2)
        return {"status": status, "sector": name, "rows": rows, "correlation": togetherness, "disclaimer": view["disclaimer"]}

    def record(self) -> dict:
        """Every saved forecast date with how much of it has matured and, where it has, how often the call was right."""
        entries = [{**e["payload"], "ts": e.get("ts")} for e in self._ledger() if e["kind"] == "vol_forecast"]
        if not entries:
            return {"rows": [], "chain_ok": True}
        # recompute only when the ledger or one of its price files changes (stat calls are cheap; grading is not)
        mark = lambda p: (p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else None
        ids = sorted({f["instrument_id"] for p in entries for f in p["forecasts"]})
        key = (mark(self.processed / "vol_ledger.jsonl"), tuple(mark(cache_path(i)) for i in ids))
        if self._cache.get("record", (None,))[0] != key:
            self._cache["record"] = (key, self._grade_record(entries))
        return self._cache["record"][1]

    def _grade_record(self, entries: list[dict]) -> dict:
        rows, bars = [], {}
        for p in entries:
            h, graded, right, rose = p["horizon_days"], 0, 0, 0
            ranged, inside, waiting = 0, 0, []
            for f in p["forecasts"]:
                iid = f["instrument_id"]
                if iid not in bars:
                    if not cache_path(iid).exists():
                        continue
                    close = self._bars(iid)
                    close = close[close.quality_flag != "FAIL"].sort_values("event_time")
                    bars[iid] = (close.event_time.dt.strftime("%Y-%m-%d").to_numpy(), close.close.to_numpy(float))
                days, prices = bars[iid]
                state, value = grade(days, prices, p["date"], h, f)
                if state == "pending":
                    waiting.append(value)
                if state == "graded":
                    above, hit = value
                    graded += 1
                    rose += int(above)
                    right += int(above == (f["prob"] > 0.5))
                    if hit is not None:
                        ranged += 1
                        inside += int(hit)
            rows.append({"date": p["date"], "horizon": h, "stocks": len(p["forecasts"]), "graded": graded, "right": right, "above": rose, "ranged": ranged, "inside": inside,
                         "days_left": max(waiting) if waiting else None})
        sessions = sorted({d for days, _ in bars.values() for d in days})
        for row, p in zip(rows, entries):                  # D-015: written after the next open, so not evidence
            row["late"] = bool(p.get("ts")) and is_late(p["ts"], p["date"], sessions)
        return {"rows": rows[::-1], "chain_ok": AuditLog(self.processed / "vol_ledger.jsonl").verify()[0]}

    def backup(self):
        """Zip of the forward ledgers (they cannot be recreated) with each hash chain's status."""
        buffer, status = io.BytesIO(), {}
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
            for path in sorted(self.processed.glob("*ledger*.jsonl")):
                z.writestr(path.name, path.read_bytes())
                status[path.name] = AuditLog(path).verify()[0]
            z.writestr("chain_status.json", json.dumps(status))
        name = f"nifty-forward-records-{self.ctx.now_fn():%Y-%m-%d}.zip"
        return Response(buffer.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})

    def next_range(self, iid: str) -> dict | None:
        """Tomorrow's high-low spread band; withheld with the same rules as other forecasts."""
        latest = _json(self.processed / "range_latest.json")
        if not latest or self.forecasts()[0] != "OK" or iid not in latest["forecasts"]:
            return None
        if (self.ctx.now_fn().date() - date.fromisoformat(latest["data_date"])).days > self.ctx.stale_days:
            return None
        return {**latest["forecasts"][iid], "data_date": latest["data_date"], "score": latest["score"]}

    def preopen(self):
        """Today's list only: yesterday's would describe a session that has already happened."""
        if self.ctx.killswitch.manual().get("tripped"):
            return {"status": "HALTED"}
        data = _json(self.processed / "preopen.json")
        if not data or data["session"] != str(self.ctx.now_fn().date()):
            return {"status": "NOT_RUN"}
        return {"status": "OK", **data, "rows": [{**r, "symbol": get_instrument(r["id"]).symbol} for r in data["rows"]]}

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
        if iid not in ingestible_instrument_ids() or not cache_path(iid).exists():
            raise HTTPException(404, "unknown instrument")
        bars = load_cached(iid)
        bars = bars[bars.quality_flag != "FAIL"].tail(260)
        status, blocks = self.forecasts()
        inst = get_instrument(iid)
        out = {"id": iid, "symbol": inst.symbol, "sector": getattr(inst, "sector", None), "status": status,
               "prices": [[str(t.date()), round(float(c), 2)] for t, c in zip(bars.event_time, bars.close)],
               "overnight_gaps": overnight_gaps(bars), "price_notes": self.price_notes_for(iid, bars), "next_range": self.next_range(iid), "time_of_day": self.time_of_day(iid),
               "forecasts": {h: {**b["forecasts"][iid], "data_date": b["data_date"]} for h, b in blocks.items() if iid in b["forecasts"]},
               "meetings": [], "record": self.track_record(iid), "forward": self.forward(iid, self._bars(iid)), "results_moves": self.results_moves(iid, self._bars(iid)), "unusual": self.unusual(self._bars(iid)),
               "peers": self.peers(iid, blocks), "range_held": {h: r["coverage_90"] for h, r in (self.replay() or {}).items()}, "filings": filing_tags.tag(self.filings(instrument=iid, limit=8), self._classifier()), "disclaimer": DISCLAIMER}
        table = self.results()
        out["results"] = company.quarter_history(table, iid)
        out["results_old"] = iid in company.behind_on_results(table, self.ctx.now_fn())
        out["delivery"] = company.delivery_summary(self._parquet("delivery_nifty50.parquet"), iid, self.ctx.now_fn())
        meetings = self._parquet("board_meetings.parquet")
        if meetings is not None:
            m = meetings[meetings.instrument_id == iid].sort_values("meeting_date").drop_duplicates("meeting_date").tail(5)
            out["meetings"] = [{"date": str(r.meeting_date.date()), "results": bool(r.is_results)} for r in m.itertuples()][::-1]
        return out

    def filings(self, q: str = "", instrument: str | None = None, limit: int = 30, category: str = ""):
        docs = self._parquet("announcements_nifty50.parquet")
        if docs is None:
            return []
        if category:
            docs = docs[docs.category == category]
        if instrument:  # one id, or several separated by commas
            docs = docs[docs.instrument_id.isin(instrument.split(",")[:60])]
        for word in q.split()[:6]:
            hit = docs.text.str.contains(word, case=False, regex=False, na=False) | docs.category.str.contains(word, case=False, regex=False, na=False)
            current = docs.instrument_id.map(current_symbol)   # a renamed company is found under either name
            docs = docs[hit | docs.instrument_id.str.contains(word, case=False, regex=False) | current.str.contains(word, case=False, regex=False)]
        docs = docs.sort_values("available_time", ascending=False).head(max(1, min(limit, 100)))
        return [{"id": r.instrument_id, "symbol": current_symbol(r.instrument_id), "date": str(r.available_time)[:10], "category": r.category,
                 "text": str(r.text)[:400], "url": r.attachment_url if str(r.attachment_url).startswith("https://") else None}
                for r in docs.itertuples()]

    def categories(self, top: int = 25) -> list[str]:
        docs = self._parquet("announcements_nifty50.parquet")
        return [] if docs is None else docs.category.value_counts().head(top).index.tolist()

    def replay(self):
        """The weekly local copy if there is one, else the committed one."""
        return _json(self.processed / "replay_recent.json") or _json(self.reports / "replay_recent.json")

    def model(self):
        rounds = [{"label": "Persistence rule", "h5": 0.598, "h20": 0.669}, {"label": "First blend", "h5": 0.671, "h20": 0.702},
                  {"label": "+ 2008–2020 history", "h5": 0.684, "h20": 0.739}, {"label": "+ extra features (20-day)", "h5": 0.684, "h20": 0.750},
                  {"label": "+ meeting dates (5-day)", "h5": 0.691, "h20": 0.750}]
        ranges = {h: (_json(self.reports / f"vol_ranges_h{h}.json") or {}).get("ranges", {}).get("model") for h in ("5", "20")}
        return {"promises": _json(self.processed / "kept_promises.json"), "reliability": self.reliability(), "recent": self.replay(), "rounds": rounds, "ranges": ranges, "direction_auc": 0.50,
                "rejected": ["Delivery %, announcement counts, FII flows", "Chronos foundation model", "Overnight US market",
                             "Intraday realised volatility", "Option-implied volatility (retest later)", "Deeper trees, ensembles, recalibration",
                             "Weighting recent data more", "US Federal Reserve meeting dates"]}

    def scorecard(self):
        """Forward AUC from the hash-chained forecast ledger; empty until forecasts mature."""
        path = self.processed / "vol_ledger.jsonl"
        if not path.exists():
            return {}
        stamp = path.stat().st_mtime
        if self._cache.get("score", (None,))[0] != stamp:
            self._cache["score"] = (stamp, score(AuditLog(path), load_universe_bars()))
        return self._cache["score"][1]

    def portfolio(self, holdings: str, horizon: int = 5):
        """Risk of a long-only mix: forecast volatility per stock combined with the past year's correlations.
        `holdings` is "NSE:INFY:50000,NSE:TCS:25000" (amounts in rupees)."""
        amounts: dict[str, float] = {}
        try:
            for part in holdings.split(",")[:60]:
                iid, amount = part.rsplit(":", 1)
                value = float(amount)
                if not (value > 0 and value < 1e12):
                    raise ValueError
                amounts[iid] = amounts.get(iid, 0.0) + value
        except ValueError:
            raise HTTPException(422, "holdings must look like NSE:INFY:50000,NSE:TCS:25000 with positive amounts") from None
        status, blocks = self.forecasts()
        block = blocks.get(str(horizon))
        if block is None:
            return {"status": status if status != "OK" else "NO_DATA"}
        unknown = sorted(set(amounts) - set(block["forecasts"]))
        if unknown:
            raise HTTPException(422, f"no forecast for: {', '.join(unknown)}")
        returns = {}
        for iid in amounts:
            bars = load_cached(iid)
            bars = bars[bars.quality_flag != "FAIL"]
            returns[iid] = np.log(bars.set_index("event_time").close).diff().tail(250)
        corr = pd.DataFrame(returns).corr().fillna(0.0).to_numpy(copy=True)
        np.fill_diagonal(corr, 1.0)
        ids = list(amounts)
        total = sum(amounts.values())
        weight = np.array([amounts[i] for i in ids]) / total
        vol = np.array([block["forecasts"][i]["forecast_vol_annualised"] for i in ids])
        usual = np.array([block["forecasts"][i]["usual_vol_annualised"] for i in ids])
        cov = np.outer(vol, vol) * corr
        variance = float(weight @ cov @ weight)
        share = weight * (cov @ weight) / variance
        period = np.sqrt(variance * horizon / 252)
        pairs = sorted(((float(corr[a, b]), ids[a], ids[b]) for a in range(len(ids)) for b in range(a + 1, len(ids))), reverse=True)[:3]

        def without(k):  # same money split among the others in their present proportions
            keep = [j for j in range(len(ids)) if j != k]
            if not keep:
                return None
            v = weight[keep] / weight[keep].sum()
            return float(np.sqrt(v @ cov[np.ix_(keep, keep)] @ v))
        test = (_json(self.reports / "portfolio_backtest.json") or {}).get(str(horizon), {})
        multiplier = test.get("multiplier_for_90pct", 1.645)   # measured on past data; the bell curve's 1.645 is too small
        return {"status": "OK", "horizon": horizon, "data_date": block["data_date"], "total": total,
                "volatility": float(np.sqrt(variance)), "usual_volatility": float(np.sqrt(weight @ (np.outer(usual, usual) * corr) @ weight)),
                "undiversified": float(weight @ vol), "typical_move": float(period * total), "large_move": float(multiplier * period * total), "large_move_held": test.get("second_half_within_calibrated"),
                "linked": [{"a": get_instrument(a).symbol, "b": get_instrument(b).symbol, "correlation": round(c, 2)} for c, a, b in pairs],
                "parts": sorted(({"without": without(k), "id": i, "symbol": get_instrument(i).symbol, "weight": float(weight[k]), "risk_share": float(share[k]),
                                  "volatility": float(vol[k])} for k, i in enumerate(ids)), key=lambda p: -p["risk_share"])}

    # label, file under data/raw, date column, days of lag before it is flagged, how it is refreshed
    SOURCES = (("Prices", "NSE_NIFTY50_INDEX.parquet", "event_time", 4, "daily refresh"),
               ("India VIX", "macro_india_vix.parquet", "event_time", 5, "daily refresh"),
               ("Board meetings", "board_meetings.parquet", "available_time", 45, "daily refresh"),
               ("Company filings", "announcements_nifty50.parquet", "available_time", 7, "daily refresh"),
               ("Delivery share", "delivery_nifty50.parquet", "event_time", 7, "daily refresh"),
               ("Foreign institution flows", "fii_flow_nifty50.parquet", "event_time", 7, "daily refresh"),
               ("Domestic institution flows", "dii_flow_nifty50.parquet", "event_time", 7, "daily refresh"),
               ("Quarterly results", "fundamentals_nifty50.parquet", "available_time", 100, "daily refresh"))

    def _usable(self, name):
        """A price file without its rejected rows: an empty bar from the vendor is not fresh data (B-56)."""
        frame = self._parquet(name)
        return frame if frame is None or "quality_flag" not in frame else frame[frame.quality_flag != "FAIL"]

    def freshness(self) -> list[dict]:
        today = self.ctx.now_fn().date()
        out = []
        for label, name, column, limit, how in self.SOURCES:
            frame = self._usable(name)
            if frame is None or frame.empty:
                out.append({"source": label, "newest": None, "age_days": None, "limit_days": limit, "late": True, "refresh_with": how})
                continue
            newest = pd.to_datetime(frame[column], utc=True).max().tz_convert("Asia/Kolkata").date()
            out.append({"source": label, "newest": str(newest), "age_days": (today - newest).days, "limit_days": limit,
                        "late": (today - newest).days > limit, "refresh_with": how})
        return out + self.lagging_stocks(today) + self.lagging_results()

    def lagging_stocks(self, today: date) -> list[dict]:
        """The index can be current while the vendor is late for some stocks (B-45): name those."""
        blocks = _json(self.processed / "volatility_latest.json") or {}
        newest = {}
        for iid in (blocks.get("5") or {}).get("forecasts", {}):
            frame = self._usable(cache_path(iid).name)
            if frame is not None and not frame.empty:
                newest[iid] = pd.to_datetime(frame.event_time, utc=True).max().tz_convert("Asia/Kolkata").date()
        if not newest:
            return []
        last = max(newest.values())
        behind = sorted(i.split(":")[-1] for i, d in newest.items() if d < last)
        return [{"source": "Each stock's prices", "newest": str(last), "age_days": (today - last).days, "limit_days": 4,
                 "late": bool(behind) or (today - last).days > 4, "behind": behind, "refresh_with": "daily refresh"}]

    def lagging_results(self) -> list[dict]:
        """One company filing keeps the results file looking fresh: name the ones that have fallen behind."""
        table = self.results()
        if table.empty:
            return []
        now = self.ctx.now_fn()
        behind = sorted(i.split(":")[-1] for i in company.behind_on_results(table, now))
        newest = table.event_time.max().date()
        return [{"source": "Each company's results", "newest": str(newest), "age_days": (now.date() - newest).days,
                 "limit_days": company.STALE_QUARTER_DAYS, "late": bool(behind), "behind": behind, "refresh_with": "daily refresh"}]

    def missed(self) -> list[str]:
        index = self._parquet("NSE_NIFTY50_INDEX.parquet")
        if index is None:
            return []
        days = pd.to_datetime(index.event_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d").tolist()
        recorded = {e["payload"]["date"] for e in self._ledger() if e["kind"] == "vol_forecast"}
        return missed_days(days, recorded)[-10:]

    def price_oddities(self):
        try:
            stamp = self.raw.stat().st_mtime_ns      # files are replaced whole, so a change to the store touches the folder
            if self._cache.get("oddities", (None,))[0] != stamp:
                self._cache["oddities"] = (stamp, anomalies.find(load_universe_bars(drop_fail=False)))
            return self._cache["oddities"][1]
        except Exception:  # noqa: BLE001  the health page must load even when the store cannot be read
            return None

    def price_notes_for(self, iid: str, bars: pd.DataFrame) -> list[dict]:
        actions = _json(self.raw / "corporate_actions.json")
        if isinstance(actions, dict):
            actions = next((v for v in actions.values() if isinstance(v, list)), [])
        if not len(bars):
            return []
        stock = get_instrument(iid)
        return price_notes(actions, (stock.symbol, *stock.aliases), str(bars.event_time.min().date()), str(bars.event_time.max().date()))

    def _classifier(self):
        if "classifier" not in self._cache:
            self._cache["classifier"] = filing_tags.load(self.processed)
        return self._cache["classifier"]

    def calendar(self, days: int = 45):
        """Events from today on that were knowable today."""
        meetings, path = self._parquet("board_meetings.parquet"), self.raw / "corporate_actions.json"
        actions = _json(path) or []
        if isinstance(actions, dict):
            actions = next((v for v in actions.values() if isinstance(v, list)), [])
        if meetings is None:
            return {"events": []}
        now = self.ctx.now_fn()
        fetched = pd.Timestamp(path.stat().st_mtime, unit="s", tz="Asia/Kolkata") if path.exists() else now
        days = min(max(days, 1), 90)
        table = events(now, meetings, actions, fetched, days=days)
        return {"as_of": str(pd.Timestamp(now).date()), "days": days,
                "events": [{"id": r.instrument_id, "symbol": current_symbol(r.instrument_id), "date": str(r.date.date()), "kind": r.kind, "detail": r.detail}
                           for r in table.itertuples()]}

    def review(self):
        """Forecasts saved in time whose window ended in the seven days up to the newest stored session."""
        path = self.processed / "vol_ledger.jsonl"
        if not path.exists():
            return {"groups": []}
        bars = load_universe_bars()
        return week_review(graded_rows(AuditLog(path), bars), sorted(set(bars.event_time.dt.strftime("%Y-%m-%d"))))

    def system(self):
        health = self.ctx.killswitch.effective(self.ctx.health_fn()).to_dict()
        ok, _ = self.ctx.audit.verify()
        ledgers = {}
        for name in ("vol_ledger", "paper_ledger", "paper_ledger_blend"):
            path = self.processed / f"{name}.jsonl"
            ledgers[name] = sum(1 for line in path.read_text().splitlines() if line.strip()) if path.exists() else 0
        return {"health": health, "model_version": self.ctx.version, "audit_ok": ok, "audit_entries": len(self.ctx.audit.read()),
                "ledger_entries": ledgers, "forecast_status": self.forecasts()[0], "scorecard": self.scorecard(), "runs": recent_runs(self.processed / "refresh_runs.jsonl"), "missed": self.missed(),
                "recent": [{"time": e["ts"][:19], "kind": e["kind"]} for e in self.ctx.audit.read()[-10:]][::-1],
                "sources": self.freshness(), "anomalies": self.price_oddities()}


def overnight_gaps(bars: pd.DataFrame, sessions: int = 250) -> list[float]:
    """Size of each opening gap against the previous close, past year, smallest first."""
    if "open" not in bars:
        return []
    gap = (bars.open / bars.close.shift(1) - 1).abs().tail(sessions).dropna()
    return sorted(round(float(x), 4) for x in gap)


def week_review(graded: pd.DataFrame, sessions: list[str]) -> dict:
    """Group the graded rows whose last session falls in the week ending at the newest session."""
    if not sessions:
        return {"groups": []}
    to = sessions[-1]
    start = str((pd.Timestamp(to) - pd.Timedelta(days=6)).date())
    at = {d: i for i, d in enumerate(sessions)}
    groups = []
    if len(graded):
        rows = graded[~graded.late.astype(bool)]
        mask = [d in at and at[d] + h < len(sessions) and start <= sessions[at[d] + h] <= to for d, h in zip(rows.date, rows.horizon)]
        due = rows[pd.Series(mask, index=rows.index, dtype=bool)]      # an empty plain list would select no columns
        for h, g in due.groupby("horizon"):
            groups.append({"horizon": int(h), "n": len(g), "dates": int(g.date.nunique()), "said": float(g.prob.mean()), "happened": float(g.y.mean()),
                           "inside": float(g.inside.mean()) if g.inside.notna().any() else None})
    return {"from": start, "to": to, "groups": groups}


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


def warm_up(data: WebData) -> threading.Thread:
    """Load prices for the scorecard in the background so the first System page is not slow."""
    def run():
        try:
            data.scorecard()
        except Exception:  # noqa: BLE001  (the page itself will report the problem)
            pass
    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    return thread


LOCAL_HOSTS = ["127.0.0.1", "localhost", "[::1]"]


def current_symbol(instrument_id: str) -> str:
    """The ticker the company trades under now (ids keep the old one: TATAMOTORS is TMPV), as on every other page (B-51)."""
    try:
        return get_instrument(instrument_id).symbol
    except KeyError:
        return instrument_id.split(":")[-1]


# Page names the app serves after "#/": a plain path such as /system is sent there instead of failing (B-49).
PAGES = ("markets", "today", "summary", "preopen", "meetings", "guide", "record", "review", "calendar", "filings", "ask", "model", "system", "portfolio", "compare")
PAGES_WITH_ARGUMENT = ("stock", "sector", "compare", "m500")


def attach_web(app: FastAPI, ctx, data: WebData | None = None, refresher: Refresher | None = None, hosts=LOCAL_HOSTS,
               market500: Market500 | None = None, intraday: Intraday500 | None = None) -> FastAPI:
    data, refresher = data or WebData(ctx), refresher or Refresher()
    # Rejects requests that reach the server under another site's name (DNS rebinding).
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(hosts))

    def refresh(x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        # A custom header cannot be sent cross-site without a CORS preflight, which this server never grants.
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "refresh can only be started from the app itself")
        if not refresher.start():
            raise HTTPException(409, "a refresh is already running")
        ctx.audit.append("refresh", {"source": "web"})
        return refresher.state

    def opened(x_requested_with: str | None = Header(None)):
        if x_requested_with != "nifty-web":
            raise HTTPException(403, "only the app itself is counted")
        usage.count(data.processed / "usage.json", str(ctx.now_fn().date()))
        return {}

    app.post("/api/opened")(opened)

    def wipe_personal(x_requested_with: str | None = Header(None), origin: str | None = Header(None), host: str = Header("")):
        if x_requested_with != "nifty-web" or (origin is not None and origin.split("//")[-1] != host):
            raise HTTPException(403, "data can only be removed from the app itself")
        return wipe.wipe(data.processed)

    app.post("/api/wipe")(wipe_personal)
    def parse_holdings(text: str = Body(..., embed=True)):
        if len(text) > holdings.MAX_BYTES:
            raise HTTPException(413, "that file is too large for a holdings list")
        actions = _json(data.raw / "corporate_actions.json") or []
        if isinstance(actions, dict):
            actions = next((v for v in actions.values() if isinstance(v, list)), [])
        return holdings.parse(text, *holdings.lookup_tables(NIFTY50, actions))

    app.post("/api/holdings/parse")(parse_holdings)
    app.get("/api/review")(data.review)
    app.get("/api/calendar")(data.calendar)
    app.post("/api/refresh")(refresh)
    app.get("/api/refresh")(lambda: refresher.state)
    app.get("/api/overview")(data.overview)
    app.get("/api/stock/{iid}")(data.stock)
    app.get("/api/filings")(data.filings)
    app.get("/api/filings/categories")(data.categories)
    app.get("/api/portfolio")(data.portfolio)
    app.get("/api/record")(data.record)
    app.get("/api/preopen")(data.preopen)
    app.get("/api/sector/{name}")(data.sector)
    app.get("/api/backup")(data.backup)
    app.get("/api/model")(data.model)
    app.get("/api/system")(data.system)
    m500 = market500 or Market500()
    app.get("/api/m500/day")(m500.day)
    app.get("/api/m500/brief")(m500.brief)
    def m500_stock(symbol: str):
        out = m500.stock(symbol)
        if out["forecast"] and (why := withheld(ctx, out["forecast_date"])):
            out |= {"forecast": None, "forecast_status": why}
        return out

    app.get("/api/m500/stock/{symbol}")(m500_stock)
    app.get("/api/m500/screen")(m500.screen)
    app.get("/api/m500/screen.csv", response_class=PlainTextResponse)(lambda segment=None, sector=None, sort="surprise": _csv(m500.screen(segment, sector, sort, csv=True)))
    i500 = intraday or Intraday500()
    app.get("/api/i500/health")(i500.health)
    app.get("/api/i500/states")(i500.states)
    app.get("/api/i500/scan")(i500.scan)
    app.get("/api/i500/scan.csv", response_class=PlainTextResponse)(i500.scan_csv)
    app.get("/api/i500/scans")(i500.saved)
    app.get("/api/i500/scans/{name}")(i500.run_saved)
    app.get("/api/i500/breadth")(i500.breadth)
    app.get("/api/i500/play")(i500.play)
    app.get("/api/i500/stock/{symbol}")(i500.stock)
    app.get("/api/i500/replay/{day}")(i500.replay_ends)
    app.get("/api/i500/replay/{day}/{end}")(i500.replay_frame)
    app.get("/", include_in_schema=False)(lambda: FileResponse(WEB_DIR / "index.html"))
    for page in PAGES:
        app.get(f"/{page}", include_in_schema=False)(lambda page=page: RedirectResponse(f"/#/{page}"))
    for page in PAGES_WITH_ARGUMENT:
        app.get(f"/{page}/{{arg}}", include_in_schema=False)(lambda arg, page=page: RedirectResponse(f"/#/{page}/{quote(arg)}"))
    app.get("/sw.js", include_in_schema=False)(lambda: FileResponse(WEB_DIR / "sw.js", media_type="text/javascript"))
    @app.middleware("http")
    async def revalidate(request, call_next):
        # Without this, browsers reuse old scripts after an update; ETags keep the re-check cheap.
        response = await call_next(request)
        if not request.url.path.startswith("/v3"):
            response.headers["Cache-Control"] = "no-cache"
        if request.url.path == "/" or request.url.path.startswith(("/static", "/sw.js", "/api")):
            # only this server's own scripts may run; the page cannot be framed or leak its address
            response.headers["Content-Security-Policy"] = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
                                                           "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
            response.headers["X-Content-Type-Options"] = "nosniff"
            response.headers["Referrer-Policy"] = "no-referrer"
        return response

    app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
    return app
