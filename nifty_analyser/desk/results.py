"""A3, A4, A5: the latest filed results against a year ago, the quarter before and the company's own trend, and one plain sentence."""
from __future__ import annotations

import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, param, signed, symbol_of, table, stored


def crore(v: float) -> str:
    return f"₹{v / 1e7:,.0f} crore".replace("-", "−")


def change(now: float, then: float | None) -> float | None:
    """Growth, only where it means something: a zero or negative base has no percentage."""
    return None if then is None or pd.isna(then) or pd.isna(now) or then <= 0 else now / then - 1


def quarters(store: Store, symbol: str) -> pd.DataFrame:
    f = store.parquet("fundamentals_nifty50.parquet")
    if f is None:
        raise NoData("No company results are stored on this computer.")
    f = f[(f.instrument_id == f"NSE:{stored(symbol)}") & (f.available_time <= store.now)]
    if not len(f):
        raise NoData(f"No filed results are stored for {symbol}. Only Nifty 50 companies have them.")
    return f.sort_values("available_time").drop_duplicates("event_time", keep="last").sort_values("event_time").set_index("event_time")


def compare(q: pd.DataFrame, field: str) -> dict:
    end = q.index[-1]
    value = q[field].iloc[-1]
    basis = q.consolidated.iloc[-1] if "consolidated" in q else None      # standalone is never compared with consolidated
    q = q if basis is None else q[q.consolidated == basis]
    near = lambda days: next((q[field].loc[t] for t in q.index if abs((end - t).days - days) <= 20), None)  # noqa: E731
    yoy = change(value, near(365))
    # the company's own trend: the median year-on-year growth of its previous four quarters
    past = [change(q[field].iloc[i], next((q[field].iloc[j] for j in range(i) if abs((q.index[i] - q.index[j]).days - 365) <= 20), None))
            for i in range(max(len(q) - 5, 0), len(q) - 1)]
    past = [p for p in past if p is not None]
    trend = float(pd.Series(past).median()) if len(past) >= 3 else None
    return {"value": value, "yoy": yoy, "qoq": change(value, near(91)), "trend": trend, "n": len(past)}


def sentence(symbol: str, end: str, revenue: dict, profit: dict) -> str:
    """Every figure in it is one of the filed or computed fields above; nothing is generated."""
    parts = [f"{symbol}, quarter to {end}: revenue {crore(revenue['value'])}"]
    if revenue["yoy"] is not None:
        parts.append(f" ({signed(revenue['yoy'], 1)} on a year earlier)")
    parts.append(f", profit {crore(profit['value'])}")
    if profit["yoy"] is not None:
        parts.append(f" ({signed(profit['yoy'], 1)})")
    return "".join(parts) + "."


@card("results", "Latest results against trend", "News", "The last filed quarter against a year ago, the quarter before and the company's own trend.",
      "NSE XBRL financial results (stored)", (param("symbol", "Stock", "INFY"),))
def results(store: Store, symbol: str = "INFY") -> dict:
    s = symbol_of(symbol)
    q = quarters(store, s)
    revenue, profit = compare(q, "revenue"), compare(q, "profit")
    end, filed = q.index[-1].strftime("%d %b %Y"), q.available_time.iloc[-1]
    rows = []
    for name, c in (("Revenue", revenue), ("Profit", profit)):
        gap = None if c["yoy"] is None or c["trend"] is None else (c["yoy"] - c["trend"]) * 100
        rows.append([name, crore(c["value"]), signed(c["yoy"], 1), signed(c["qoq"], 1), signed(c["trend"], 1),
                     "–" if gap is None else f"{gap:+.1f} points".replace("-", "−")])
    notes = [sentence(s, end, revenue, profit), f"{q.consolidated.iloc[-1]} figures as filed on {filed:%d %b %Y}.",
             "Trend is the median year-on-year growth of the previous four quarters. It is the company's own record, not an analyst estimate."]
    if (store.now - filed).days > 100:
        notes.insert(0, "A newer quarter may have been filed since the stored copy was made.")
    return {"asof": str(filed.date()), "tables": [table(["Line", "This quarter", "Year on year", "On last quarter", "Own trend", "Against trend"], rows, s)],
            "notes": notes}
