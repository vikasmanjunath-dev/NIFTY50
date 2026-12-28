"""A8 order-win sizing and A7 what changed against the company's previous filing of the same kind. Headline text only; no PDF is read."""
from __future__ import annotations

import difflib
import re

import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, day_label, number, param, stock_link, symbol_of, table
from nifty_analyser.desk.groups import group

# only rupee amounts with an explicit unit; dollar and unitless figures are left alone rather than converted or guessed
AMOUNT = re.compile(r"(?:\bRs\.?|\bINR|₹)\s*([\d,]*\d(?:\.\d+)?)\s*(lakhs?\s+crores?|crores?|cr\b|lakhs?|million|mn\b|billion|bn\b)", re.I)
UNIT = {"lakh c": 1e12, "cr": 1e7, "lakh": 1e5, "mi": 1e6, "mn": 1e6, "bi": 1e9, "bn": 1e9}


def amounts(text: str) -> list[float]:
    out = []
    for value, unit in AMOUNT.findall(str(text)):
        u = " ".join(unit.lower().replace("lakhs", "lakh").split())
        out.append(float(value.replace(",", "")) * next(v for k, v in UNIT.items() if u.startswith(k)))
    return out


# money demanded from the company, not an order it won
CHARGE = re.compile(r"(?i)\b(demand (?:order|notice)|tax demand|demand of|penalt\w*|show[- ]cause|assessment order|"
                    r"(?:gst|tax|sebi|court|tribunal) order|order (?:from|of|by|passed by) (?:the )?(?:[\w&.]+ ){0,3}(?:gst|tax|sebi|court|tribunal))\b")


def crore(rupees: float) -> str:
    return f"₹{rupees / 1e7:,.0f} crore" if rupees >= 1e8 else f"₹{rupees / 1e7:,.2f} crore"


def yearly_revenue(store: Store, instrument: str) -> tuple[float, str] | None:
    """Revenue of the last four filed quarters on one basis, as known now; None without four consecutive quarters."""
    d = store.parquet("fundamentals_nifty50.parquet")
    if d is None:
        return None
    d = d[(d.instrument_id == instrument) & (d.available_time <= store.now) & d.revenue.notna()].sort_values("event_time")
    d = d.drop_duplicates("event_time", keep="last").tail(4)
    if len(d) < 4 or d.consolidated.nunique() != 1 or (d.event_time.iloc[-1] - d.event_time.iloc[0]).days > 300 \
            or (store.now - d.event_time.iloc[-1]).days > 250 or d.revenue.sum() <= 0:
        return None
    return float(d.revenue.sum()), f"{d.event_time.iloc[-1]:%b %Y}"


@card("orders", "Order wins against revenue", "News", "Contract amounts stated in filings, beside the company's last four quarters of revenue.",
      "NSE announcements (stored headlines); filed quarterly results (Nifty 50 only)", (param("days", "Days back", "30", "number"),))
def orders(store: Store, days="30") -> dict:
    n = int(number(days, "Days back", 1, 400))
    docs = store.filings()
    docs = docs[docs["at"] >= store.now - pd.Timedelta(days=n)]
    rows, unstated = [], 0
    for r in docs.itertuples():
        kind = group(r.category)
        if kind == "regulatory / legal" or CHARGE.search(r.text):
            continue
        if kind != "order / contract" and not re.search(r"(?i)\b(order|contract)s?\b.*\b(worth|valued?|wins?|bags?|secure[sd]?)\b|\b(wins?|bags?|secure[sd]?)\b.*\b(order|contract)", r.text):
            continue
        found = amounts(r.text)
        if len(found) != 1:          # several figures: which one is the order cannot be told from a headline
            unstated += 1
            continue
        base = yearly_revenue(store, r.id)
        url = r.url if str(r.url).startswith("https://") else None
        rows.append([day_label(r.at, store.now, clock=False), stock_link(r.symbol), crore(found[0]), "revenue not stored" if not base else f"{found[0] / base[0]:.1%}",
                     "–" if not base else f"four quarters to {base[1]}", {"text": r.text[:220], "href": url} if url else r.text[:220]])
    if not rows:
        raise NoData(f"No order filing of the past {n} days states one rupee amount in its headline.")
    return {"asof": str(docs["at"].max().date()), "tables": [table(["Filed", "Stock", "Amount stated", "Of a year's revenue", "Revenue period", "Filing"], rows[:200])],
            "notes": [f"{unstated} order filings state no rupee amount, or several, in the headline; the attached document is not read.",
                      "The amount is as the company worded it. It may run over several years, include taxes or be a group figure.",
                      "Revenue is stored for Nifty 50 companies only."]}


def words(text: str) -> list[str]:
    return re.findall(r"[\w.,%₹-]+", str(text))


def difference(old: str, new: str) -> tuple[str, str]:
    """(words only in the new text, words only in the old one), each as runs joined by '; '."""
    a, b = words(old), words(new)
    added, gone = [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, [w.lower() for w in a], [w.lower() for w in b], autojunk=False).get_opcodes():
        if op != "equal":
            gone.append(" ".join(a[i1:i2]))
            added.append(" ".join(b[j1:j2]))
    return "; ".join(x for x in added if x) or "nothing", "; ".join(x for x in gone if x) or "nothing"


@card("changed", "What changed since the last such filing", "News", "Each of a company's latest filings beside its previous one of the same category.",
      "NSE announcements (stored headlines)", (param("symbol", "Stock", "INFY"),))
def changed(store: Store, symbol: str = "INFY") -> dict:
    s = symbol_of(symbol)
    docs = store.filings()
    docs = docs[docs.symbol == s]
    rows = []
    for category, g in docs.groupby("category", sort=False):
        if len(g) < 2 or not category:
            continue
        new, old = g.iloc[0], g.iloc[1]
        added, gone = difference(old.text, new.text)
        url = new.url if str(new.url).startswith("https://") else None
        rows.append((new["at"], [f"{new['at']:%d %b %Y}", {"text": category, "href": url} if url else category, f"{old['at']:%d %b %Y}",
                                 added[:200], gone[:200]]))
    if not rows:
        raise NoData(f"No two filings of the same category are stored for {s}.")
    return {"asof": str(docs["at"].max().date()), "tables": [table(["Latest", "Category", "Previous", "Words new this time", "Words no longer there"], [r for _, r in sorted(rows, key=lambda x: x[0], reverse=True)][:40], s)],
            "notes": ["This compares headlines word by word. It does not read the attached documents, and a different wording need not mean a different fact."]}
