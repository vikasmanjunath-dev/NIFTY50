"""The trading day by date (it changed twice in 2026) and E11 square-off and auction reminders.

The dates and times are from secondary sources (confirm against NSE circular CMTR/77355)."""
from __future__ import annotations

from nifty_analyser.desk.core import NoData, Store, card, table


def regime(day: str, derivatives: bool = True) -> dict:
    """Continuous-session close and closing-auction window in force on `day` for a stock with (or without) derivatives."""
    if derivatives and "2026-08-03" <= day <= "2026-12-04":
        return {"close": "15:15", "auction": "15:15 to 15:30", "name": "F&O stocks, auction from 15:15"}
    if day >= "2026-12-07":
        return {"close": "15:30", "auction": "15:30 to 15:40", "name": "auction after 15:30"}
    return {"close": "15:30", "auction": "none", "name": "no closing auction"}


@card("reminders", "Square-off and auction reminders", "Risk", "An on-screen reminder before your broker squares off and before the close.",
      "NSE session times (secondary sources); your broker's time, typed by you")
def reminders(store: Store) -> dict:
    day = str(store.now.date())
    r = regime(day)
    rows = [["Regular session", "09:15", r["close"]], ["Closing auction", *(r["auction"].split(" to ") if r["auction"] != "none" else ["–", "–"])]]
    return {"asof": day, "tables": [table(["Part of the day", "From", "To"], rows)], "widget": {"kind": "reminders", "close": r["close"], "weekend": store.now.weekday() >= 5},
            "notes": ["Brokers square off intraday positions at their own times and change them. Type yours below; nothing is assumed.",
                      "Reminders work only while this page is open. Exchange holidays are not known here.",
                      "The times shown are for stocks with futures and options; from 3 August to 4 December 2026 other stocks traded to 15:30."]}
