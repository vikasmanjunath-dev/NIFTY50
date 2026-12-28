"""Dated company events with the time each became known (T-282).

Meetings carry their filing time and index changes their announcement date. NSE's corporate-action list carries no
announcement time, so an ex-date is known only from the day our copy of the list was fetched: asked about any earlier
moment, it is left out rather than assumed."""
from __future__ import annotations

from datetime import timedelta

import pandas as pd

from nifty_analyser.data.index_membership import build_membership_change_log
from nifty_analyser.data.instrument_master import NIFTY50

COLUMNS = ["instrument_id", "date", "kind", "detail", "known_at"]


def _ist(t) -> pd.Timestamp:
    t = pd.Timestamp(t)
    return t.tz_convert("Asia/Kolkata") if t.tzinfo else t.tz_localize("Asia/Kolkata")


def events(as_of, meetings: pd.DataFrame, actions: list[dict], fetched, changes: pd.DataFrame | None = None, days: int = 45) -> pd.DataFrame:
    """Events dated from `as_of` to `days` ahead that were knowable at `as_of`, soonest first."""
    now = _ist(as_of)
    first, last = now.normalize(), now.normalize() + pd.Timedelta(days=days)
    rows = [(m.instrument_id, _ist(m.meeting_date), "results" if m.is_results else "meeting", "board meeting", _ist(m.available_time))
            for m in meetings.itertuples() if m.instrument_id in NIFTY50]
    by_symbol = {s: iid for iid, i in NIFTY50.items() for s in (i.symbol, *i.aliases)}
    for a in actions:
        iid = by_symbol.get((a.get("symbol") or "").strip())
        if not iid:
            continue
        day = pd.to_datetime(a.get("exDate"), format="%d-%b-%Y", errors="coerce")
        if pd.notna(day):
            rows.append((iid, _ist(day), "ex_date", " ".join((a.get("subject") or "").split()), _ist(fetched)))
    changes = build_membership_change_log() if changes is None else changes
    rows += [(c.instrument_id, _ist(c.event_time), "joins_index" if str(c.action).upper().startswith("ADD") else "leaves_index",
              c.reason, _ist(c.available_time)) for c in changes.itertuples()]
    out = pd.DataFrame(rows, columns=COLUMNS)
    if out.empty:
        return out
    out = out[(out.date >= first) & (out.date <= last) & (out.known_at <= now)]
    return out.drop_duplicates(["instrument_id", "date", "kind", "detail"]).sort_values(["date", "instrument_id"]).reset_index(drop=True)


def stored_holidays(path) -> set:
    """The owner's holidays.txt: one YYYY-MM-DD a line, '#' starts a note. No file, no holidays."""
    try:
        lines = path.read_text().splitlines()
    except (OSError, UnicodeDecodeError):
        return set()
    return {word for line in lines if (word := line.split("#")[0].strip())}


def sessions_behind(newest, now, holidays: set) -> int:
    """Sessions that closed after `newest` and have no prices here. Today counts only after 19:00."""
    upto = now.date() + timedelta(days=int(now.hour >= 19))
    days = (newest + timedelta(days=i) for i in range(1, (upto - newest).days))
    return sum(d.weekday() < 5 and str(d) not in holidays for d in days)


def is_stale(behind: int) -> bool:
    """The one rule for every page: a single missing weekday may be a holiday nobody entered."""
    return behind >= 2


def next_gap(today, holidays: set, look: int = 10) -> dict | None:
    """The first run of closed days starting within `look` days that includes a weekday holiday (a plain weekend is not listed).
    `reopens` is the first session after it."""
    day = _ist(today).normalize()
    closed = lambda d: d.weekday() >= 5 or str(d.date()) in holidays
    for offset in range(look):
        start = day + pd.Timedelta(days=offset)
        if not closed(start) or (offset and closed(start - pd.Timedelta(days=1))):
            continue
        first, end = start, start
        while closed(first - pd.Timedelta(days=1)):     # asked inside a closed run: judge the whole run
            first -= pd.Timedelta(days=1)
        while closed(end + pd.Timedelta(days=1)):
            end += pd.Timedelta(days=1)
        run = pd.date_range(first, end)
        if any(d.weekday() < 5 for d in run):
            return {"first": str(start.date()), "last": str(end.date()), "reopens": str((end + pd.Timedelta(days=1)).date())}
    return None
