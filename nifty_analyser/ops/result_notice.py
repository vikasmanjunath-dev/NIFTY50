"""A desktop notice when a company you hold or watch had its results meeting (F-022). Off unless you turn it on.

Turn on:  the "Results notices" button on the app's My summary page. It writes data/processed/result_notice.json: stock ids only, no amounts.
Turn off: the same place, or delete that file (the app's "Remove my holdings and journal" deletes it too)

Only the dates of results meetings announced to NSE are read, so a filing made later than the meeting day is not seen here."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from nifty_analyser.data.timestamps import write_text_atomic
from nifty_analyser.config import DATA_PROCESSED_DIR, DATA_RAW_DIR
from nifty_analyser.ops.notify import notify
from nifty_analyser.ops.routes.common import current_symbol

LIST, SEEN = "result_notice.json", "result_notice_seen.json"
LOOK_BACK = 3     # days: a meeting on Friday is still told on Monday


ID = re.compile(r"NSE:[A-Z0-9&-]{1,30}")
MOST = 600        # the Nifty 500 and some room


def state(processed: Path) -> dict:
    """Whether notices are on, for which ids, and the day the list was saved."""
    path = processed / LIST
    if not path.exists():
        return {"on": False, "ids": [], "saved": None}
    try:
        saved = json.loads(path.read_text())
        ids = [x for x in saved.get("watch", [])] + [x[0] for x in saved.get("holdings", []) if isinstance(x, list) and x]
        ids = sorted({i for i in ids if isinstance(i, str) and i.startswith("NSE:")})
    except (ValueError, AttributeError, TypeError):
        ids = []          # a damaged hand-made copy: still on, so it can be saved again or turned off
    return {"on": True, "ids": ids, "saved": str(date.fromtimestamp(path.stat().st_mtime))}


def save(processed: Path, watch: list, holdings: list) -> dict:
    if len(watch) > MOST or len(holdings) > MOST or not all(isinstance(i, str) and ID.fullmatch(i) for i in [*watch, *holdings]):
        raise ValueError("the list must hold NSE stock ids only")
    if not watch and not holdings:
        raise ValueError("star or add a stock first")
    processed.mkdir(parents=True, exist_ok=True)
    write_text_atomic(processed / LIST, json.dumps({"watch": sorted(set(watch)), "holdings": [[i] for i in sorted(set(holdings))]}))
    return state(processed)


def off(processed: Path) -> dict:
    for name in (LIST, SEEN):
        (processed / name).unlink(missing_ok=True)
    return state(processed)


def names(saved: dict) -> set[str]:
    ids = [x for x in saved.get("watch", [])] + [x[0] for x in saved.get("holdings", []) if isinstance(x, list) and x]
    return {current_symbol(i) for i in ids if isinstance(i, str) and i.startswith("NSE:")}


def held_meetings(raw: Path, mine: set[str], today: date) -> list[str]:
    """"SYMBOL|date" of results meetings for these names in the last few days."""
    out = set()
    for name in ("board_meetings.parquet", "board_meetings500.parquet"):
        if (raw / name).exists():
            m = pd.read_parquet(raw / name, columns=["instrument_id", "meeting_date", "is_results"])
            days = m.meeting_date.dt.strftime("%Y-%m-%d")
            keep = m.is_results & (days >= str(today - timedelta(days=LOOK_BACK))) & (days < str(today))      # today's may not have met yet
            out |= {f"{current_symbol(i)}|{d}" for i, d in zip(m[keep].instrument_id, days[keep]) if current_symbol(i) in mine}
    return sorted(out)


def run(processed: Path = DATA_PROCESSED_DIR, raw: Path = DATA_RAW_DIR, today: date | None = None, tell=notify) -> str | None:
    """The notice sent, or None when off or nothing is new. Each meeting is told once."""
    path = processed / LIST
    if not path.exists():
        return None
    saved = json.loads(path.read_text())
    found = held_meetings(raw, names(saved if isinstance(saved, dict) else {}), today or date.today())
    seen_path = processed / SEEN
    seen = set(json.loads(seen_path.read_text())) if seen_path.exists() else set()
    new = [k for k in found if k not in seen]
    if not new:
        return None
    symbols = sorted({k.split("|")[0] for k in new})
    text = f"Results meetings held: {', '.join(symbols[:5])}{f' and {len(symbols) - 5} more' if len(symbols) > 5 else ''}. Read the filings in the app."
    tell(text)
    write_text_atomic(seen_path, json.dumps(found))
    return text
