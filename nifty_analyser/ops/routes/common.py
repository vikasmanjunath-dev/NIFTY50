"""Helpers shared by the page groups."""
import csv
import io
import json
from datetime import date
from pathlib import Path

from nifty_analyser.data.instrument_master import get_instrument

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


def current_symbol(instrument_id: str) -> str:
    """The ticker the company trades under now (ids keep the old one: TATAMOTORS is TMPV), as on every other page (B-51)."""
    try:
        return get_instrument(instrument_id).symbol
    except KeyError:
        return instrument_id.split(":")[-1]
