"""Read-only intraday API over the stored state table and replay store (T-182, KR8.6). Local only (the app's host guard applies, D-014).

States come from scripts/snapshot_states.py (`i500_states.parquet`), replay frames from scripts/replay_day.py (`i500_replay/`). Nothing here writes, routes an
order or gives advice (R-18); bad input gets a 4xx with a short message. Numbers that are missing are null, never zero."""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from fastapi import HTTPException, Query

from nifty_analyser.config import DATA_PROCESSED_DIR, REPORTS_DIR
from nifty_analyser.features.intraday_breadth import breadth as _breadth
from nifty_analyser.features.intraday_play import in_play
from nifty_analyser.features.intraday_vwap import bands
from nifty_analyser.ops import intraday_replay as replay

NOTE = "Describes where each stock stands on completed 5-minute bars. It does not forecast, explain or recommend."
SYMBOL = re.compile(r"^[A-Z0-9&-]{1,20}\Z")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}\Z")
END = re.compile(r"^\d{2}:\d{2}\Z")
SEGMENTS = ("large", "mid", "small")


def _clean(df: pd.DataFrame) -> list[dict]:
    """Records with NaN as null. Times keep their own offset: to_json(date_format="iso") would convert 15:30 India time to 10:00Z and the page would show the wrong hour."""
    df = df.copy()
    for c in df.columns:
        if isinstance(df[c].dtype, pd.DatetimeTZDtype):
            df[c] = df[c].map(lambda t: None if pd.isna(t) else t.isoformat())
    return json.loads(df.to_json(orient="records"))


def _scanner():
    """Imported on use: the scanner module imports web.py (for its CSV writer), and web.py imports this module."""
    from nifty_analyser.ops import intraday_scanner
    return intraday_scanner


class Intraday500:
    def __init__(self, processed: Path = DATA_PROCESSED_DIR, reports: Path = REPORTS_DIR):
        self.processed, self.reports = Path(processed), Path(reports)
        self.states_path = self.processed / "i500_states.parquet"
        self.replay_dir = self.processed / "i500_replay"
        self.scans_dir = self.processed / "i500_scans"
        self.bars_dir = self.processed.parent / "raw" / "intraday_bars" / "interval=5m"

    def _states(self) -> pd.DataFrame:
        if not self.states_path.exists():
            raise HTTPException(503, "No intraday states yet (scripts/snapshot_states.py)")
        try:
            return pd.read_parquet(self.states_path)
        except Exception as exc:        # caught mid-write
            raise HTTPException(503, "The intraday state file is being written; try again") from exc

    @staticmethod
    def _stored(read, *args, **kw):
        """A replay read; a damaged file is a message, not a server error."""
        try:
            return read(*args, **kw)
        except (OSError, ValueError) as exc:
            raise HTTPException(503, "That stored replay cannot be read; run scripts/replay_day.py again") from exc

    def health(self) -> dict:
        s = self._states()
        return {"names": int(len(s)), "as_of": str(s.bar_end.max()), "stale_names": int(s.stale.sum()), "segments": {k: int(v) for k, v in s.segment.value_counts().items()},
                "replay_days": sorted(p.stem for p in self.replay_dir.glob("*.parquet")) if self.replay_dir.exists() else [], "note": NOTE}

    def states(self, segment: str | None = Query(None), group: str | None = Query(None), sort: str = Query("symbol"), desc: bool = Query(False),
               page: int = Query(0), size: int = Query(50)) -> dict:
        s = self._states()
        conds = []
        if segment is not None:
            if segment not in SEGMENTS:
                raise HTTPException(400, f"segment must be one of {SEGMENTS}")
            conds.append(["segment", "==", segment])
        if group is not None:
            conds.append(["group", "==", group])
        return self._scan(s, conds, sort, desc, page, size)

    @staticmethod
    def _scan(states, conds, sort, desc, page, size) -> dict:
        try:
            r = _scanner().scan(states, conds, sort=sort, desc=desc, page=page, size=size)
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        return {**r, "note": NOTE}

    @staticmethod
    def _conditions(cond: list[str]) -> list:
        out = []
        for c in cond:
            parts = c.split("|")
            if len(parts) != 3:
                raise HTTPException(400, "a condition is column|operator|value")
            col, op, val = parts
            if op == "in":
                v = [x for x in val.split(",") if x]
            elif val.strip().lower().lstrip("+-") in ("nan", "inf", "infinity", ""):
                raise HTTPException(400, f"a condition value must be a number or text, not {val!r}")
            else:
                try:
                    v = float(val)
                except ValueError:
                    v = {"true": True, "false": False}.get(val.lower(), val)
            out.append([col, op, v])
        return out

    def scan(self, cond: list[str] = Query([]), sort: str | None = Query(None), desc: bool = Query(True), page: int = Query(0), size: int = Query(50)) -> dict:
        return self._scan(self._states(), self._conditions(cond), sort, desc, page, size)

    def scan_csv(self, cond: list[str] = Query([]), sort: str | None = Query(None), desc: bool = Query(True)) -> str:
        states, conds, rows, page = self._states(), self._conditions(cond), [], 0
        while True:                     # every match, however many names the table holds
            r = self._scan(states, conds, sort, desc, page, 500)
            rows, page = rows + r["rows"], page + 1
            if page >= r["pages"]:
                return _scanner().to_csv(rows)

    def saved(self) -> dict:
        names = sorted(p.stem for p in self.scans_dir.glob("*.json")) if self.scans_dir.exists() else []
        return {"scans": names}

    def run_saved(self, name: str, page: int = Query(0)) -> dict:
        try:
            spec = _scanner().load(self.scans_dir, name)
        except ValueError as exc:
            raise HTTPException(404, str(exc)) from exc
        return self._scan(self._states(), spec["conditions"], spec.get("sort"), True, page, 50)

    def breadth(self) -> dict:
        s = self._states()
        snap = pd.DataFrame({"symbol": s.symbol, "segment": s.segment, "close": s.last_close, "prev_close": s.prev_close, "vwap": s.vwap, "day_high": s.day_high,
                             "day_low": s.day_low, "high": s.bar_high, "low": s.bar_low})
        return {"as_of": str(s.bar_end.max()), "breadth": _breadth(snap), "note": NOTE}

    def play(self, top: int = Query(10)) -> dict:
        if top < 1 or top > 50:
            raise HTTPException(400, "top must be 1 to 50")
        s = self._states()
        snap = pd.DataFrame({"symbol": s.symbol, "sector": s.sector, "ret": s.ret})
        z = np.log(s.rvol.where(s.rvol > 0))
        mad = (z - z.median()).abs().median() * 1.4826
        if mad and mad > 0:
            snap["volume_z"] = (z - z.median()) / mad
        return {"as_of": str(s.bar_end.max()), **in_play(snap, top=top), "note": NOTE}

    def _session_path(self, symbol: str, bar_end) -> list[dict]:
        """Price and VWAP through the state's own session, from the stored 5-minute bars, stopping where the state stops. [] if they cannot be read."""
        end = pd.Timestamp(bar_end)
        try:
            b = pd.read_parquet(self.bars_dir / f"{end:%Y-%m}.parquet", filters=[("symbol", "==", symbol)])
        except Exception:               # no bar store, or caught mid-write: the caller falls back to the replay
            return []
        done = pd.to_datetime(b.event_time).dt.tz_convert(end.tz) + pd.Timedelta(minutes=5)
        b = b[(done.dt.date == end.date()) & (done <= end)].drop_duplicates(["symbol", "event_time"]).sort_values("event_time").reset_index(drop=True)
        if b.empty:
            return []
        t = pd.to_datetime(b.event_time).dt.tz_convert(end.tz) + pd.Timedelta(minutes=5)
        return _clean(pd.DataFrame({"replay_end": t.dt.strftime("%H:%M"), "last_close": b.close, "vwap": bands(b, ks=()).vwap}))

    def stock(self, symbol: str) -> dict:
        if not SYMBOL.match(symbol):
            raise HTTPException(404, "not an index stock")
        s = self._states()
        row = s[s.symbol == symbol]
        if row.empty:
            raise HTTPException(404, "no intraday state for that stock")
        state_day = f"{pd.Timestamp(row.bar_end.iloc[0]):%Y-%m-%d}"
        path, path_day = self._session_path(symbol, row.bar_end.iloc[0]), state_day
        days = sorted(p.stem for p in self.replay_dir.glob("*.parquet")) if self.replay_dir.exists() else []
        if not path and days:           # an earlier session; the page says so
            f = self._stored(pd.read_parquet, self.replay_dir / f"{days[-1]}.parquet", filters=[("symbol", "==", symbol)])
            path, path_day = _clean(f[["replay_end", "last_close", "vwap", "rvol", "pos_in_range"]].sort_values("replay_end")), days[-1]
        return {"state": _clean(row)[0], "replay_day": path_day if path else None, "path": path, "pattern_evidence": self._pattern_evidence(), "note": NOTE}

    def _pattern_evidence(self) -> dict | None:
        """What the pattern study found, read from its report so the page's wording cannot drift from it (R-23)."""
        p = self.reports / "pattern_evidence.json"
        try:
            r = json.loads(p.read_text())
            return {"class_counts": r["class_counts"], "best_class_possible": r["best_class_possible"]}
        except (OSError, ValueError, KeyError):
            return None

    def replay_ends(self, day: str) -> dict:
        if not DAY.match(day):
            raise HTTPException(400, "day must look like 2026-12-18")
        ends = self._stored(replay.bar_ends, self.replay_dir, day)
        if not ends:
            raise HTTPException(404, "no replay stored for that day")
        return {"day": day, "bars": ends}

    def replay_frame(self, day: str, end: str, page: int = Query(0), size: int = Query(50)) -> dict:
        if not DAY.match(day) or not END.match(end):
            raise HTTPException(400, "day must look like 2026-12-18 and the bar end like 10:35")
        f = self._stored(replay.frame, self.replay_dir, day, end)
        if f.empty:
            raise HTTPException(404, "that bar is not stored")
        return self._scan(f, [], "symbol", False, page, size)
