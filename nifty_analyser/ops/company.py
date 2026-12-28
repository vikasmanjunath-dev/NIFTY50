"""Figures the pages show about a company and the market: quarterly results, delivery share, institution flows.
Descriptive only. None of it feeds the volatility forecast. Callers pass rows already filtered to what was published."""
from __future__ import annotations

import pandas as pd


COLUMNS = ["instrument_id", "event_time", "available_time", "revenue", "profit", "eps_basic", "basis"]
STALE_QUARTER_DAYS = 140      # the next quarter's results are due well inside this
STALE_FLOW_DAYS = 10
STALE_DELIVERY_DAYS = 10


def _date(value) -> str:
    return str(pd.Timestamp(value).date())


def _number(value):
    return None if value is None or pd.isna(value) else float(value)


def _growth(now, before):
    """Change on the same quarter a year earlier; meaningless from a zero or loss-making base."""
    if now is None or before is None or before <= 0:
        return None
    return round(now / before - 1.0, 4)


def limit_count(frame: pd.DataFrame | None, symbol: str, now: pd.Timestamp) -> dict | None:
    """Sessions in the Nifty 500 daily table where the stock closed stuck at a price limit (read from the day's bar, not an exchange list)."""
    if frame is None or frame.empty:
        return None
    mine = frame[(frame.symbol == symbol) & (frame.event_time <= now)].sort_values("event_time").tail(250)
    if mine.empty:
        return None
    return {"days": int(mine.limit_day.fillna(False).astype(bool).sum()), "sessions": int(len(mine)),
            "from": _date(mine.event_time.iloc[0]), "to": _date(mine.event_time.iloc[-1])}


def results_table(frames: list[tuple[pd.DataFrame | None, float]], now: pd.Timestamp) -> pd.DataFrame:
    """One row per company and quarter (the first filing of it), in rupees. ``frames`` is (rows, rupee multiplier).
    ``restated``: a later filing of that quarter, on the same basis, gave a different revenue or profit."""
    parts = []
    for frame, unit in frames:
        if frame is None or frame.empty:
            continue
        part = frame[(frame.quality_flag != "FAIL") & (frame.available_time <= now)].copy()
        part["basis"] = part["consolidated"] if "consolidated" in part else "Non-Consolidated"   # insurer PDFs
        part = part[COLUMNS]
        part = part[~((part.revenue == 0) & (part.profit == 0))].copy()     # an empty template, not a result
        part[["revenue", "profit"]] = part[["revenue", "profit"]].astype(float) * unit
        parts.append(part)
    if not parts:
        return pd.DataFrame(columns=COLUMNS)
    out = pd.concat(parts, ignore_index=True).sort_values(["instrument_id", "event_time", "available_time"])
    same = out.groupby(["instrument_id", "event_time", "basis"], dropna=False)
    out["restated"] = (same.revenue.transform("nunique") > 1) | (same.profit.transform("nunique") > 1)
    first = out.drop_duplicates(["instrument_id", "event_time"], keep="first").reset_index(drop=True)
    later: dict = {}
    for r in out[out.restated].itertuples():
        later.setdefault((r.instrument_id, r.event_time, r.basis), []).append((_date(r.available_time), _number(r.revenue), _number(r.profit)))
    # every later filing whose figures differ from the first one, in filing order
    first["restatements"] = [[{"filed": f, "revenue": v, "profit": p} for f, v, p in later.get((r.instrument_id, r.event_time, r.basis), [])[1:]
                              if (v, p) != (_number(r.revenue), _number(r.profit))] for r in first.itertuples()]
    return first


def quarter_history(table: pd.DataFrame, instrument_id: str, quarters: int = 6) -> list[dict]:
    """Newest first, with year-on-year change found by quarter-end date rather than by counting rows."""
    mine = table[table.instrument_id == instrument_id]
    by_quarter = {_date(r.event_time): r for r in mine.itertuples()}
    out = []
    for r in list(mine.itertuples())[::-1][:quarters]:
        year_ago = by_quarter.get(_date(pd.Timestamp(r.event_time) - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)))
        row = {"quarter": _date(r.event_time), "filed": _date(r.available_time), "revenue": _number(r.revenue),
               "profit": _number(r.profit), "eps": _number(r.eps_basic), "basis": r.basis, "restated": bool(getattr(r, "restated", False)),
               "restatements": getattr(r, "restatements", [])}
        if year_ago is not None and year_ago.basis != r.basis:     # company alone against group is not growth
            year_ago = None
        for key, column in (("revenue_yoy", "revenue"), ("profit_yoy", "profit")):
            before = _number(getattr(year_ago, column)) if year_ago is not None else None
            row[f"{column}_year_ago"] = before
            row[key] = _growth(row[column], before)
        row["restated_year_ago"] = bool(getattr(year_ago, "restated", False))
        out.append(row)
    return out


def results_summary(history: list[dict]) -> str | None:
    """The newest quarter in two plain sentences, each figure with its period. A missing comparison is said, never filled in."""
    if not history:
        return None
    r = history[0]
    before = _date(pd.Timestamp(r["quarter"]) - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0))
    out = []
    for key, label in (("revenue", "Revenue"), ("profit", "Profit after tax")):
        now, then, growth = r[key], r[f"{key}_year_ago"], r[f"{key}_yoy"]
        if now is None:
            out.append(f"{label} for the quarter to {r['quarter']} is not on file.")
            continue
        text = f"{label} for the quarter to {r['quarter']} was {_crore(now)}"
        if then is None:
            out.append(f"{text}; no comparable figure for the quarter to {before} is on file.")
        elif growth is None:
            out.append(f"{text}, against {_crore(then)} for the quarter to {before}; no percentage is given from a zero or loss-making base.")
        else:
            out.append(f"{text}, {'up' if growth > 0 else 'down' if growth < 0 else 'unchanged,'} {abs(growth):.1%} from {_crore(then)} for the quarter to {before}.")
    return " ".join(out)


def _crore(rupees: float) -> str:
    return f"{'−' if round(rupees / 1e7) < 0 else ''}₹{abs(round(rupees / 1e7)):,} cr"


def behind_on_results(table: pd.DataFrame, now: pd.Timestamp) -> dict[str, str]:
    """Companies whose newest quarter on file is old enough that a later one should have been filed."""
    newest = table.groupby("instrument_id").event_time.max()
    return {iid: _date(end) for iid, end in newest.items() if (now - end).days > STALE_QUARTER_DAYS}


def reported_recently(table: pd.DataFrame, ids: set, now: pd.Timestamp, days: int = 7) -> list[dict]:
    """Quarters filed in the last ``days`` days, newest filing first."""
    fresh = table[table.instrument_id.isin(ids) & (table.available_time > now - pd.Timedelta(days=days))]
    out = []
    for r in fresh.sort_values("available_time", ascending=False).itertuples():
        latest = quarter_history(table[table.event_time <= r.event_time], r.instrument_id, 1)[0]
        out.append({"id": r.instrument_id, **latest})
    return out


def delivery_summary(frame: pd.DataFrame | None, instrument_id: str, now: pd.Timestamp) -> dict | None:
    """Share of traded shares actually delivered: latest day, 20-day and one-year averages."""
    if frame is None:
        return None
    mine = frame[(frame.instrument_id == instrument_id) & (frame.quality_flag != "FAIL") & (frame.available_time <= now)]
    mine = mine.sort_values("event_time").tail(250)
    if len(mine) < 20 or now - mine.event_time.iloc[-1] > pd.Timedelta(days=STALE_DELIVERY_DAYS):
        return None
    share = mine.delivery_pct / 100.0
    return {"date": _date(mine.event_time.iloc[-1]), "latest": round(float(share.iloc[-1]), 4),
            "avg20": round(float(share.tail(20).mean()), 4), "year": round(float(share.mean()), 4), "days": int(len(mine))}


def flow_summary(frames: dict[str, pd.DataFrame | None], now: pd.Timestamp) -> list[dict]:
    """Net institution buying (+) or selling (-) of shares, rupees crore: latest day and last 20 reported days."""
    out = []
    for who, frame in frames.items():
        if frame is None:
            continue
        rows = frame[(frame.quality_flag != "FAIL") & (frame.available_time <= now)].sort_values("event_time")
        if rows.empty or now - rows.event_time.iloc[-1] > pd.Timedelta(days=STALE_FLOW_DAYS):
            continue
        last = rows.tail(20).net_investment_cr.astype(float)
        out.append({"who": who, "date": _date(rows.event_time.iloc[-1]), "latest": round(float(last.iloc[-1]), 1),
                    "sum": round(float(last.sum()), 1), "days": int(len(last))})
    return out
