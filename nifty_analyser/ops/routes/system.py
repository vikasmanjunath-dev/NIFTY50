"""Health page sources: data freshness, missed days, price oddities."""
import json
from datetime import date
from pathlib import Path

import pandas as pd

from nifty_analyser.features.calendar import is_stale, sessions_behind, stored_holidays
from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.ops import anomalies, company
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.runlog import missed_days
from nifty_analyser.ops.routes.common import _json


class SystemPages:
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
        if _json(self.raw / "corporate_actions.json") is None:
            out.append({"source": "Corporate actions (splits, bonuses, dividends)", "newest": None, "age_days": None, "limit_days": 7, "late": True,
                        "refresh_with": "python3 scripts/fetch_corporate_actions.py"})
        return out + self.lagging_stocks(today) + self.lagging_results()

    def records_check(self) -> dict:
        """Read-only: does every ledger's hash chain verify, and how old is the newest backup folder."""
        ledgers = []
        for path in sorted(self.processed.glob("*ledger*.jsonl")):
            ok, bad = AuditLog(path).verify()
            ledgers.append({"name": path.name, "ok": ok, "first_bad_entry": bad})
        setting = self.processed / "backup_dir.txt"
        backup = {"set": setting.exists(), "newest_days": None, "reachable": False}
        if setting.exists():
            target = Path(setting.read_text().strip()).expanduser()
            backup["reachable"] = target.is_dir()
            folders = [p for p in target.glob("nifty-ledgers-*") if p.is_dir()] if target.is_dir() else []
            if folders:
                newest = pd.Timestamp(max(p.stat().st_mtime for p in folders), unit="s", tz="Asia/Kolkata")
                backup["newest_days"] = max((self.ctx.now_fn().date() - newest.date()).days, 0)
        return {"ledgers": ledgers, "backup": backup}

    def staleness(self) -> dict:
        """Weekdays since the newest usable price, for the banner on every page. Today counts only after 19:00.
        Exchange holidays are not known ahead, so one missing weekday is not called stale."""
        frame = self._usable("NSE_NIFTY50_INDEX.parquet")
        if frame is None or frame.empty:
            return {"newest": None, "behind": 0, "stale": False, "updated": None}
        newest = pd.to_datetime(frame.event_time, utc=True).max().tz_convert("Asia/Kolkata").date()
        now = self.ctx.now_fn()
        upto = now.date() + timedelta(days=int(now.hour >= 19))
        behind = sum((newest + timedelta(days=i)).weekday() < 5 for i in range(1, (upto - newest).days))
        return {"newest": str(newest), "behind": behind, "stale": behind >= 2, "updated": self._last_update()}

    def _last_update(self) -> str | None:
        """Day the last successful refresh finished; unreadable lines are skipped."""
        path, day = self.processed / "refresh_runs.jsonl", None
        for line in path.read_text(errors="replace").splitlines() if path.exists() else []:
            try:
                run = json.loads(line)
                day = str(run["finished"])[:10] if run.get("ok") else day
            except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
                continue
        return day

    def lagging_stocks(self, today: date) -> list[dict]:
        """The index can be current while the vendor is late for some stocks (B-45): name those."""
        blocks = _json(self.processed / "volatility_latest.json") or {}
        newest = {}
        for iid in (blocks.get("5") or {}).get("forecasts", {}):
            frame = self._usable(self._path(iid).name)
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
