"""E9 replay trainer (with E10's honest costs): a stored session handed to the browser to walk through bar by bar."""
from __future__ import annotations

import numpy as np

from nifty_analyser.desk.bars import DAY, clock, view
from nifty_analyser.desk.core import NoData, Store, card, number, param, symbol_of
from nifty_analyser.features.intraday_costs import round_trip


@card("trainer", "Replay trainer", "Your trades", "Practise on a stored session, one bar at a time, with real charges.",
      "Stored 5-minute bars; charges from features/intraday_costs.py", (param("symbol", "Stock", "INFY"), DAY, param("qty", "Shares per trade", "100", "number", lo=1, hi=1000000.0)))
def trainer(store: Store, symbol: str = "INFY", day: str = "", qty="100") -> dict:
    s = symbol_of(symbol)
    q = int(number(qty, "Shares", 1, 1e6))
    v = view(store, day)
    j = v.idx(s)
    bars = [[clock(k + 1), *(round(float(x[k, j]), 2) for x in (v.open, v.high, v.low, v.close)), int(np.nan_to_num(v.volume[k, j]))]
            for k in range(v.n) if np.isfinite(v.close[k, j])]
    if len(bars) < 10:
        raise NoData(f"Too few bars are stored for {s} on {v.day}.")
    price = bars[0][4]
    rate = round_trip(price, price, q, "long", day=v.day)["total"] / (2 * price * q)      # charges as a share of both legs' value
    try:
        docs = store.filings()
        docs = docs[(docs.symbol == s) & (docs["at"].dt.strftime("%Y-%m-%d") == v.day)].sort_values("at")
        news = [[f"{r.at:%H:%M}", r.category] for r in docs.head(30).itertuples()]
    except NoData:
        news = []
    return {"asof": f"{v.day}, {s} (stored bars)", "widget": {"kind": "trainer", "bars": bars, "first": 3, "qty": q, "rate": rate, "news": news},
            "notes": [f"Each paper trade is {q} shares, filled at the next bar's open, with charges. The whole day is already in this page, so it practises habits, not foresight. Real fills are worse: there is a spread and your own order moves price."]}
