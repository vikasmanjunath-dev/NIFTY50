"""A11 company memory: what the last results days did. A14: how often a large move precedes a filing. A15: exchange queries."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, day_label, number, param, pct, signed, stock_link, stored, symbol_of, table, times


@card("memory", "Last results days", "News", "What this company's last results days did.",
      "desk/baselines.json (5-minute bars and filings, 2022 to 2025)", (param("symbol", "Stock", "INFY"),))
def memory(store: Store, symbol: str = "INFY") -> dict:
    s = symbol_of(symbol)
    b = store.base["symbols"].get(stored(s))
    if not b or not b["results"]:
        raise NoData(f"No past results days are stored for {s}. Only 58 large stocks have them.")
    rows = [[r["day"], r["filed"], signed(r["gap"]), pct(r["range"]), times(r["range_x"]), signed(r["open_to_close"])] for r in reversed(b["results"])]
    pre = store.tables.get("price_before", {})
    notes = ["History, not a forecast. The reaction day is the filing day, or the next session when filed at 15:00 or later.",
             "Gaps are adjusted for splits, bonuses and dividends."]
    if pre:
        notes.append(f"A price move of 3× usual in the 20 minutes before a filing happened before {pct(pre['share_big_before_filing'])} of filings, "
                     f"against {pct(pre['same_stock_and_time_no_filing'])} of ordinary moments (n={pre['events']}): too close to chance to flag single cases.")
    return {"asof": store.base["built_to"], "tiles": [["Median range, results days", times(b["results_range_x"]), f"vs usual, n={b['results_n']}"]],
            "tables": [table(["Reaction day", "Filed", "Gap at open", "Day range", "Range vs usual", "Open to close"], rows, s)], "notes": notes}


QUERY = r"(?i)clarification|news verification|rumour"


@card("clarifications", "Exchange queries and replies", "News", "When an exchange asks a company to explain news or a price move.",
      "NSE announcements (stored)", (param("days", "Days back", "30", "number", lo=1, hi=400),))
def clarifications(store: Store, days="30") -> dict:
    n = int(number(days, "Days back", 1, 400))
    docs = store.filings()
    docs = docs[(docs["at"] >= store.now - pd.Timedelta(days=n)) & (docs.category.str.contains(QUERY) | docs.text.str.contains(QUERY))]
    if not len(docs):
        raise NoData(f"No exchange queries or replies in the past {n} days.")
    rows = []
    for r in docs.head(100).itertuples():
        reply = "reply" if any(w in f"{r.category} {r.text}".lower() for w in ("reply", "response", "submitted", "with respect to")) else "query or notice"
        url = r.url if str(r.url).startswith("https://") else None
        rows.append([r.at.strftime("%d %b %H:%M"), stock_link(r.symbol), reply, {"text": r.text[:240], "href": url} if url else r.text[:240]])
    return {"asof": str(store.filings()["at"].max().date()), "tables": [table(["Filed", "Stock", "Kind", "Text"], rows)],
            "notes": ["Matched on the words clarification, news verification and rumour. Query or reply is read from the wording and can be wrong."]}
