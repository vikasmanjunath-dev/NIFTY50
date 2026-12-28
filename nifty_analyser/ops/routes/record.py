"""Live record, weekly review and ledger backup."""
import json
import io
import zipfile

import pandas as pd
from fastapi.responses import Response

from nifty_analyser.data.store import load_universe_bars
from nifty_analyser.ops.audit import AuditLog
from nifty_analyser.ops.ledger_crypt import HAND_FILES
from nifty_analyser.ops.vol_forecast import grade, graded_rows, is_late
from nifty_analyser.ops.route_cache import cached


class RecordPages:
    def record(self) -> dict:
        """Every saved forecast date with how much of it has matured and, where it has, how often the call was right."""
        entries = [{**e["payload"], "ts": e.get("ts")} for e in self._ledger() if e["kind"] == "vol_forecast"]
        if not entries:
            return {"rows": [], "chain_ok": True}
        # recompute only when the ledger or one of its price files changes (stat calls are cheap; grading is not)
        mark = lambda p: (p.stat().st_mtime_ns, p.stat().st_size) if p.exists() else None
        ids = sorted({f["instrument_id"] for p in entries for f in p["forecasts"]})
        key = (mark(self.processed / "vol_ledger.jsonl"), tuple(mark(self._path(i)) for i in ids))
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
                    if not self._path(iid).exists():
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
            for name in HAND_FILES:
                if (self.processed / name).is_file():
                    z.writestr(name, (self.processed / name).read_bytes())
            z.writestr("chain_status.json", json.dumps(status))
        name = f"nifty-forward-records-{self.ctx.now_fn():%Y-%m-%d}.zip"
        return Response(buffer.getvalue(), media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="{name}"'})

    @cached
    def review(self):
        """Forecasts saved in time whose window ended in the seven days up to the newest stored session."""
        path = self.processed / "vol_ledger.jsonl"
        if not path.exists():
            return {"groups": []}
        bars = load_universe_bars()
        return week_review(graded_rows(AuditLog(path), bars), sorted(set(bars.event_time.dt.strftime("%Y-%m-%d"))))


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
