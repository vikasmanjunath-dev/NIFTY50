"""Company facts per stock from filed quarters and NSE's corporate-action list (T-224).

EPS is restated to today's share count: a quarter filed before a bonus or split is multiplied by that action's factor.
Anything that cannot be stated that way is left out with its reason, never guessed."""
from __future__ import annotations

import re

import pandas as pd

from nifty_analyser.data.adjust import events, factors

_AMOUNT = re.compile(r"(?:\brs\b|\bre\b)\.?\s*-?\s*(\d+(?:\.\d+)?)", re.I)
MAX_PE = 100
STALE_DAYS = 200      # a quarter end older than this is not "the latest results"


def _naive(t) -> pd.Timestamp:
    t = pd.Timestamp(t)
    return (t.tz_convert("Asia/Kolkata").tz_localize(None) if t.tzinfo else t).normalize()


def dividends(actions: list[dict]) -> pd.DataFrame:
    """symbol, ex_date, rupees per share. `rupees` is NaN where the subject names a dividend but no amount."""
    rows = {}
    for a in actions:
        subject = " ".join((a.get("subject") or "").split())
        date = pd.to_datetime(a.get("exDate"), format="%d-%b-%Y", errors="coerce")
        if "dividend" not in subject.lower() or pd.isna(date):
            continue
        found = [float(x) for x in _AMOUNT.findall(subject)]
        rows[(a["symbol"].strip(), date, subject.lower())] = sum(found) if found else float("nan")
    return pd.DataFrame([(s, d, v) for (s, d, _), v in rows.items()], columns=["symbol", "ex_date", "rupees"])


def _since(table: pd.DataFrame, symbols: tuple, after: pd.Timestamp, until: pd.Timestamp) -> float:
    """Product of the split and bonus factors with an ex-date in (after, until]."""
    t = table[table.symbol.isin(symbols) & (table.ex_date > after) & (table.ex_date <= until)]
    return float(t.factor.prod())


class Actions:
    """NSE's list, parsed once and asked per stock."""

    def __init__(self, actions: list[dict]):
        self.factors, self.dividends, self.unpriced = factors(actions), dividends(actions), events(actions)


def company_facts(quarters: pd.DataFrame, actions: Actions, symbols: tuple, close: float, as_of) -> tuple[dict, dict]:
    """`quarters`: one stock's filed quarters (event_time, available_time, revenue, profit, eps_basic).
    Returns (values, reasons): every missing value has a reason under the same key."""
    today = _naive(as_of)
    q = quarters[quarters.available_time.map(_naive) <= today].sort_values("event_time")
    q = q.drop_duplicates("event_time", keep="last")
    values: dict = {}
    reasons: dict = {}
    keys = ("revenue_ttm", "profit_ttm", "margin", "revenue_yoy", "profit_yoy", "eps_ttm", "pe")

    def missing(names, why):
        for n in names:
            if n not in values:
                reasons.setdefault(n, why)

    ends = [_naive(t) for t in q.event_time]
    if not ends:
        missing(keys, "no filed quarter")
    elif (today - ends[-1]).days > STALE_DAYS:
        missing(keys, f"latest filed quarter ends {ends[-1].date()}")
    else:
        months = [e.year * 12 + e.month for e in ends]
        row = {m: r for m, (_, r) in zip(months, q.iterrows())}
        last = months[-1]
        four = [row.get(last - 3 * i) for i in range(4)]
        if any(r is None for r in four):
            missing(("revenue_ttm", "profit_ttm", "eps_ttm", "pe"), "fewer than 4 consecutive quarters on file")
        else:
            for name, column in (("revenue_ttm", "revenue"), ("profit_ttm", "profit")):
                if all(pd.notna(r[column]) for r in four):
                    values[name] = float(sum(r[column] for r in four))
            eps = [r.eps_basic * _since(actions.factors, symbols, _naive(r.available_time), today) if pd.notna(r.eps_basic) else None for r in four]
            start = _naive(four[-1].event_time) - pd.offsets.MonthBegin(3)
            changed = [d for s, d in actions.unpriced if s in symbols and start <= d <= today]
            if changed:
                missing(("eps_ttm", "pe"), f"share structure changed on {max(changed).date()} and cannot be restated")
            elif None in eps:
                missing(("eps_ttm", "pe"), "earnings per share missing for a quarter")
            else:
                values["eps_ttm"] = float(sum(eps))
                if values["eps_ttm"] <= 0:
                    reasons["pe"] = "no profit over the last 4 quarters"
                elif close / values["eps_ttm"] > MAX_PE:
                    reasons["pe"] = f"earnings are too small against the price for a P/E (above {MAX_PE})"
                else:
                    values["pe"] = float(close / values["eps_ttm"])
        now, before = row[last], row.get(last - 12)
        if pd.notna(now.revenue) and now.revenue and pd.notna(now.profit):
            values["margin"] = float(now.profit / now.revenue)
        for name, column in (("revenue_yoy", "revenue"), ("profit_yoy", "profit")):
            if before is not None and pd.notna(before[column]) and before[column] > 0 and pd.notna(now[column]):
                values[name] = float(now[column] / before[column] - 1)
        missing(keys, "not filed for the quarter or the year-earlier quarter")

    year = actions.dividends[actions.dividends.symbol.isin(symbols) & (actions.dividends.ex_date > today - pd.DateOffset(years=1))
                             & (actions.dividends.ex_date <= today)]
    if year.rupees.isna().any():
        reasons["dividend_yield"] = "a dividend in the past year has no amount in NSE's list"
    else:
        paid = sum(r.rupees * _since(actions.factors, symbols, r.ex_date, today) for r in year.itertuples())
        values["dividend_yield"] = float(paid / close)
    return values, reasons
