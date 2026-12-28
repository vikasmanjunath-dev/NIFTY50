"""A16 overnight digest and F13 recap: what was filed between the last close and now, the few that matter first."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.desk.core import IST, NoData, Store, card, day_label, day_text, number, param, table
from nifty_analyser.desk.news import COLUMNS, FOLDED, ranked, row, score_note
from nifty_analyser.desk.session import regime

QUIET = ("routine paperwork", "analyst meet / presentation")


def previous_close(store: Store, day: str) -> pd.Timestamp:
    """15:30 of the last session before `day`. When prices stop early, the newest session stored (said on the card)."""
    past = [d for d in store.sessions() if d < day]
    if not past:
        raise NoData("No earlier session is stored.")
    return pd.Timestamp(f"{past[-1]} {regime(past[-1])['close']}", tz=IST)


def worth(events: list[dict]) -> list[dict]:
    return [x for x in events if x["flags"] or x["group"] not in FOLDED and x["score"] is not None and x["score"] >= 1.5 * x["any"]]


@card("digest", "Overnight digest", "News", "What was filed after the last close, the items that matter first.",
      "NSE announcements and board-meeting notices (stored); reports/catalogue_tables.json", (param("day", "Morning of", "", "date"), param("most", "Show at most", "15", "number", lo=1, hi=60), param("mute", "Mute types (comma separated)")))
def digest(store: Store, day: str = "", most="15", mute: str = "") -> dict:
    day = day or str(store.now.date())
    start = previous_close(store, day)
    end = min(pd.Timestamp(f"{day} 09:15", tz=IST), store.now)
    docs = store.filings()
    newest = docs["at"].iloc[0] if len(docs) else None
    docs = docs[(docs["at"] >= start) & (docs["at"] < end)]
    events = ranked(store, docs) if len(docs) else []
    muted = {m.strip().lower() for m in mute.split(",") if m.strip()}
    # F1: at most `most` items, red flags first then by score; F4: muted types are dropped, except where a red flag is raised
    useful = worth(events)
    top = [x for x in useful if x["flags"] or x["group"] not in muted][: int(number(most, "Show at most", 1, 60))]
    notes = [f"Window: {day_label(start, store.now)} to {day_label(end, store.now)} India time.", score_note(store)]
    if newest is not None and end - newest > pd.Timedelta(hours=12):
        notes.insert(0, f"Filings were last received {day_label(newest, store.now)}. This digest may be missing some: run the daily update.")
    over = store.tables.get("size", {}).get("results / board outcome", {}).get("overnight_first15", {})
    if over.get("median"):
        notes.insert(1, f"Results filed outside hours were followed by a first 15 minutes of {over['median']:.1f}× the usual range (median, n={over['n']}).")
    return {"asof": day, "tiles": [["Filed", str(len(docs)), "since the last close"], ["Shown", str(len(top)), f"of {len(useful)} worth reading"],
                                   ["Results", str(sum(x["group"] == "results / board outcome" for x in events)), "companies"]],
            "tables": [table(COLUMNS, [row(store, x) for x in top], "Worth reading")], "notes": notes,
            "widget": {"kind": "speak", "lines": [f"{x['symbol']}, {x['group']}" + (f", {', '.join(x['flags'])}" if x["flags"] else "") for x in top[:10]]}}


@card("recap", "Day recap", "News", "After the close: what was filed in the session and what the price range did.",
      "NSE announcements (stored); daily prices (stored)", (param("day", "Day", "", "date"),))
def recap(store: Store, day: str = "") -> dict:
    day = day or (store.sessions() or [""])[-1]
    docs = store.filings()
    docs = docs[day_text(docs["at"]) == day]
    events = worth(ranked(store, docs)) if len(docs) else []
    rows = []
    for x in events[:40]:
        try:
            d = store.daily(x["symbol"])
            at = d.index.get_loc(day)
            usual = ((d.high - d.low) / d.open).iloc[max(at - 60, 0):at].median()
            did = (d.high.iloc[at] - d.low.iloc[at]) / d.open.iloc[at]
            what = f"{did / usual:.1f}× usual day range" if at >= 20 and usual > 0 else "not enough history"
        except (NoData, KeyError):
            what = "price not stored"
        r = row(store, x)
        rows.append([r[0], r[1], r[2], r[3], what, r[5]])
    if not rows:
        raise NoData(f"Nothing above the usual was filed on {day}.")
    return {"asof": day, "tables": [table(["Filed", "Stock", "Score when filed", "Type", "What the day did", "Filing"], rows)],
            "notes": ["The day range includes everything that happened that day, not only the filing."]}
