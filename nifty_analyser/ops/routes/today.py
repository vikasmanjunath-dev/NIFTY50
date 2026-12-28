"""Today and model pages: overview, changes, meetings ahead, market mood, past reliability, live score."""
from datetime import date

import numpy as np
import pandas as pd

from nifty_analyser.data.instrument_master import get_instrument
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.features.calendar import is_stale, sessions_behind, stored_holidays
from nifty_analyser.ops import company
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.vol_forecast import score
from nifty_analyser.ops.routes.common import DISCLAIMER, _json


class TodayPages:
    def overview(self):
        status, blocks = self.forecasts()
        rows = {}
        for horizon, block in blocks.items():
            for iid, f in block["forecasts"].items():
                inst = get_instrument(iid)
                rows.setdefault(iid, {"id": iid, "symbol": inst.symbol, "aliases": list(inst.aliases),
                                      "sector": getattr(inst, "sector", None)})[f"h{horizon}"] = f
        newest = max((date.fromisoformat(b["data_date"]) for b in blocks.values()), default=None)
        behind = sessions_behind(newest, self.ctx.now_fn(), stored_holidays(self.processed / "holidays.txt")) if newest else 0
        return {"status": status, "data_date": str(newest) if newest else None, "stale": is_stale(behind),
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

    def _backtest(self, horizon: str):
        path = self.processed / f"vol_oos_h{horizon}.parquet"
        return pd.read_parquet(path) if path.exists() else None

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
        # grades change when prices arrive too; price files are replaced whole, which touches their folder
        stamp = (path.stat().st_mtime_ns, self.raw.stat().st_mtime_ns if self.raw.exists() else None)
        if self._cache.get("score", (None,))[0] != stamp:
            self._cache["score"] = (stamp, score(AuditLog(path), load_universe_bars()))
        return self._cache["score"][1]
