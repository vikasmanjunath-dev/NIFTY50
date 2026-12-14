"""Figures the pages show about a company and the market: quarterly results, delivery share, institution flows.
Descriptive only. None of it feeds the volatility forecast. Callers pass rows already filtered to what was published."""
from __future__ import annotations

import pandas as pd


def _date(value) -> str:
    return str(pd.Timestamp(value).date())


def _number(value):
    return None if value is None or pd.isna(value) else float(value)


def _growth(now, before):
    """Change on the same quarter a year earlier; meaningless from a zero or loss-making base."""
    if now is None or before is None or before <= 0:
        return None
    return round(now / before - 1.0, 4)


def results_table(frames: list[tuple[pd.DataFrame | None, float]], now: pd.Timestamp) -> pd.DataFrame:
    """One row per company and quarter (the first filing of it), in rupees. ``frames`` is (rows, rupee multiplier)."""
    parts = []
    for frame, unit in frames:
        if frame is None or frame.empty:
            continue
        part = frame[(frame.quality_flag != "FAIL") & (frame.available_time <= now)][
            ["instrument_id", "event_time", "available_time", "revenue", "profit", "eps_basic"]].copy()
        part[["revenue", "profit"]] = part[["revenue", "profit"]].astype(float) * unit
        parts.append(part)
    if not parts:
        return pd.DataFrame(columns=["instrument_id", "event_time", "available_time", "revenue", "profit", "eps_basic"])
    out = pd.concat(parts, ignore_index=True).sort_values(["instrument_id", "event_time", "available_time"])
    return out.drop_duplicates(["instrument_id", "event_time"], keep="first").reset_index(drop=True)


def quarter_history(table: pd.DataFrame, instrument_id: str, quarters: int = 6) -> list[dict]:
    """Newest first, with year-on-year change found by quarter-end date rather than by counting rows."""
    mine = table[table.instrument_id == instrument_id]
    by_quarter = {_date(r.event_time): r for r in mine.itertuples()}
    out = []
    for r in list(mine.itertuples())[::-1][:quarters]:
        year_ago = by_quarter.get(_date(pd.Timestamp(r.event_time) - pd.DateOffset(years=1) + pd.offsets.MonthEnd(0)))
        row = {"quarter": _date(r.event_time), "filed": _date(r.available_time), "revenue": _number(r.revenue),
               "profit": _number(r.profit), "eps": _number(r.eps_basic)}
        for key, column in (("revenue_yoy", "revenue"), ("profit_yoy", "profit")):
            row[key] = _growth(row[column], _number(getattr(year_ago, column)) if year_ago is not None else None)
        out.append(row)
    return out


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
    if len(mine) < 20:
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
        if rows.empty:
            continue
        last = rows.tail(20).net_investment_cr.astype(float)
        out.append({"who": who, "date": _date(rows.event_time.iloc[-1]), "latest": round(float(last.iloc[-1]), 1),
                    "sum": round(float(last.sum()), 1), "days": int(len(last))})
    return out
