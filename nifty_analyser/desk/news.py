"""A: filings intelligence. Impact score (A1), expected size (A2), one event once (A10), red flags (A9)."""
from __future__ import annotations

import re

import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, param, pct, stock_link, table, times
from nifty_analyser.desk.groups import group

# Phrases that call for attention whatever the type's usual price effect. Plain description, never a verdict.
RED_FLAGS = [
    ("auditor leaving", r"(resign\w*|cessation)[^.]{0,80}auditor|auditor[^.]{0,80}(resign|cessation)"),
    ("finance chief or CEO leaving", r"(resign\w*|cessation)[^.]{0,80}(chief (financial|executive) officer|\bcfo\b|\bceo\b|managing director)"
     r"|(chief (financial|executive) officer|\bcfo\b|\bceo\b|managing director)[^.]{0,80}(resign|cessation)"),
    ("shares pledged", r"(?<!release of )(?<!revocation of )\bpledge(?!.{0,20}releas)|(?<!release of )(?<!revocation of )encumbrance"),
    ("rating cut or default", r"downgrad|\bdefault\b|rating watch (with )?negative|outlook[^.]{0,30}negative"),
    ("penalty, raid or fraud report", r"penalt|search and seizure|\braid\b|fraud|show cause|insolvency"),
]
_FLAGS = [(name, re.compile(pat, re.I)) for name, pat in RED_FLAGS]
COLLAPSE_BELOW = 25


def flags(category: str, text: str) -> list[str]:
    hay = f"{category}. {text}"
    return [name for name, rx in _FLAGS if rx.search(hay)]


def score(store: Store, category: str, text: str) -> dict:
    """0-100: the share of past filings of this type (2022-24) whose bar or the next was among the busiest tenth of bars."""
    g = group(category)
    b = store.base["filing_types"].get(g)
    s = None if not b or b["moved_train"] is None else round(100 * b["moved_train"])
    return {"group": g, "score": s, "base": b or {}, "flags": flags(category, text)}


def expected(b: dict) -> str:
    """A2: what this type usually did, in words."""
    if not b or b.get("bar") is None:
        return "no past record"
    if max(b["bar"], b["next"]) < 1.1:
        return f"usual range (n={b['n']})"
    return f"{times(max(b['bar'], b['next']))} usual range; {times(b['after_15m'])} after 15 min (n={b['n']})"


def ranked(store: Store, docs: pd.DataFrame) -> list[dict]:
    """One row per company, type and hour (A10), scored, red flags first then by score."""
    seen: dict[tuple, dict] = {}
    for r in docs.itertuples():
        s = score(store, r.category, r.text)
        key = (r.symbol, s["group"], r.at.floor("h"))
        if key in seen:
            seen[key]["copies"] += 1
            seen[key]["flags"] = sorted(set(seen[key]["flags"]) | set(s["flags"]))
            continue
        seen[key] = {"symbol": r.symbol, "at": r.at, "category": r.category, "text": r.text, "url": r.url, "copies": 1, **s}
    return sorted(seen.values(), key=lambda x: (bool(x["flags"]), x["score"] or 0, x["at"]), reverse=True)


def row(x: dict) -> list:
    text = x["text"][:220] + ("…" if len(x["text"]) > 220 else "")
    what = x["group"] + (f" ({x['copies']} filings)" if x["copies"] > 1 else "") + (f" · {', '.join(x['flags'])}" if x["flags"] else "")
    url = x["url"] if str(x["url"]).startswith("https://") else None
    return [x["at"].strftime("%d %b %H:%M"), stock_link(x["symbol"]), "–" if x["score"] is None else str(x["score"]), what, expected(x["base"]),
            {"text": text, "href": url} if url else text]


COLUMNS = ["Filed", "Stock", "Score", "Type", "What this type usually did", "Filing"]


def score_note(store: Store) -> str:
    return ("Score: of past Nifty 50 filings of the same type (2022-24), the share followed by one of the busiest tenth of 5-minute bars. "
            f"Ranking 2025 filings by it scores AUC {store.base['type_score_auc_2025']} (0.5 is chance). Exploratory; it says nothing about direction.")


@card("impact", "Filings by likely impact", "News", "Every filing of a day, scored, with routine ones folded away.",
      "NSE announcements (stored); base rates in desk/baselines.json", (param("day", "Day", "", "date"), param("all", "Show routine", "no", "select", ["no", "yes"])))
def impact(store: Store, day: str = "", all: str = "no") -> dict:
    docs = store.filings()
    if not len(docs):
        raise NoData("No filings are stored up to now.")
    day = day or str(docs["at"].iloc[0].date())
    docs = docs[docs["at"].dt.strftime("%Y-%m-%d") == day]
    if not len(docs):
        raise NoData(f"No filings stored for {day}.")
    events = ranked(store, docs)
    loud = [x for x in events if x["flags"] or (x["score"] or 0) >= COLLAPSE_BELOW and x["group"] != "routine paperwork"]
    shown = events if all == "yes" else loud
    return {"asof": day, "tiles": [["Filings", str(len(docs)), "as filed"], ["Events", str(len(events)), "repeats joined"],
                                   ["Folded away", str(len(events) - len(loud)), "routine or low score"]],
            "tables": [table(COLUMNS, [row(x) for x in shown[:200]])], "notes": [score_note(store)]}


@card("flags", "Red flags", "News", "Auditor or finance chief leaving, pledges, rating cuts, penalties.",
      "NSE announcements (stored), phrase rules in desk/news.py", (param("days", "Days back", "14", "number"), param("symbol", "Stock (optional)")))
def red_flags(store: Store, days="14", symbol: str = "") -> dict:
    from nifty_analyser.desk.core import number

    n = int(number(days, "Days back", 1, 400))
    docs = store.filings()
    docs = docs[docs["at"] >= store.now - pd.Timedelta(days=n)]
    if symbol.strip():
        docs = docs[docs.symbol == symbol.strip().upper()]
    found = [x for x in ranked(store, docs) if x["flags"]]
    found.sort(key=lambda x: x["at"], reverse=True)
    if not found:
        raise NoData(f"No red-flag phrases in the stored filings of the past {n} days.")
    return {"tables": [table(COLUMNS, [row(x) for x in found[:200]])],
            "notes": ["Found by fixed phrases in the category and headline, so some are routine once read. Open the filing before acting on it.",
                      "A release of a pledge is not flagged; anything inside the attached PDF is not read."]}
