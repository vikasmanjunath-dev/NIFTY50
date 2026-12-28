"""Sector, filings, calendar, pre-open and portfolio pages."""
import numpy as np
import pandas as pd
from fastapi import HTTPException

from nifty_analyser.features.calendar import events, next_gap, stored_holidays
from nifty_analyser.data.instrument_master import get_instrument
from nifty_analyser.ops import company
from nifty_analyser.ops.routes.common import _json, current_symbol


class BrowsePages:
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

    def filings(self, q: str = "", instrument: str | None = None, limit: int = 30, category: str = ""):
        docs = self._parquet("announcements_nifty50.parquet")
        if docs is None:
            return []
        if category:
            docs = docs[docs.category == category]
        if instrument:  # one id, or several separated by commas
            docs = docs[docs.instrument_id.isin(instrument.split(",")[:600])]   # stars on Nifty 500 names must not crowd out the covered ones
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

    def calendar(self, days: int = 45):
        """Events from today on that were knowable today."""
        meetings, path = self._parquet("board_meetings.parquet"), self.raw / "corporate_actions.json"
        read = _json(path)
        actions, missing = read or [], read is None
        if isinstance(actions, dict):
            actions = next((v for v in actions.values() if isinstance(v, list)), [])
        if meetings is None:
            return {"events": [], "actions_missing": missing}
        now = self.ctx.now_fn()
        fetched = pd.Timestamp(path.stat().st_mtime, unit="s", tz="Asia/Kolkata") if path.exists() else now
        days = min(max(days, 1), 90)
        table = events(now, meetings, actions, fetched, days=days)
        return {"as_of": str(pd.Timestamp(now).date()), "gap": next_gap(now, stored_holidays(self.processed / "holidays.txt")), "days": days, "actions_missing": missing,
                "events": [{"id": r.instrument_id, "symbol": current_symbol(r.instrument_id), "date": str(r.date.date()), "kind": r.kind, "detail": r.detail}
                           for r in table.itertuples()]}

    def preopen(self):
        """Today's list only: yesterday's would describe a session that has already happened."""
        if self.ctx.killswitch.manual().get("tripped"):
            return {"status": "HALTED"}
        data = _json(self.processed / "preopen.json")
        if not data or data["session"] != str(self.ctx.now_fn().date()):
            # weekend sessions happen (Budget day), so a list made for today is always shown
            return {"status": "NO_SESSION" if self.ctx.now_fn().weekday() >= 5 else "NOT_RUN"}
        return {"status": "OK", **data, "rows": [{**r, "symbol": get_instrument(r["id"]).symbol} for r in data["rows"]]}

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
            bars = self._load(iid)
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
                "worst_days": self.worst_days(amounts),
                "linked": [{"a": get_instrument(a).symbol, "b": get_instrument(b).symbol, "correlation": round(c, 2)} for c, a, b in pairs],
                "parts": sorted(({"without": without(k), "id": i, "symbol": get_instrument(i).symbol, "weight": float(weight[k]), "risk_share": float(share[k]),
                                  "volatility": float(vol[k])} for k, i in enumerate(ids)), key=lambda p: -p["risk_share"])}

    def worst_days(self, amounts: dict[str, float], n: int = 10) -> list[dict]:
        """Today's amounts applied to the index's `n` largest one-day falls on file. A name without both closes of that
        day is left out of the sum and named. A description of stored days, not a test or a forecast."""
        index = self._parquet("NSE_NIFTY50_INDEX.parquet")
        if index is None:
            return []

        def closes(frame):
            if "quality_flag" in frame:
                frame = frame[frame.quality_flag != "FAIL"]
            days = pd.to_datetime(frame.event_time, utc=True).dt.tz_convert("Asia/Kolkata").dt.strftime("%Y-%m-%d")
            return pd.Series(frame.close.to_numpy(), index=days).sort_index()
        market = closes(index)
        move = market.pct_change()
        before = dict(zip(market.index[1:], market.index[:-1]))
        held = {iid: closes(self._load(iid)) for iid in amounts}
        out = []
        for day, fall in move[move < 0].nsmallest(n).items():
            used = {i: s for i, s in held.items() if day in s.index and before[day] in s.index}
            out.append({"date": day, "index_move": float(fall), "covered": float(sum(amounts[i] for i in used)),
                        "rupees": float(sum(amounts[i] * (s[day] / s[before[day]] - 1) for i, s in used.items())) if used else None,
                        "missing": sorted(get_instrument(i).symbol for i in amounts if i not in used)})
        return out

