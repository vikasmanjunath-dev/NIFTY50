"""A: filings intelligence. Impact score (A1), expected size (A2), one event once (A10), red flags (A9)."""
from __future__ import annotations

import re

import pandas as pd

from nifty_analyser.desk.core import NoData, Store, card, day_label, day_text, param, stock_link, symbol_of, table, times
from nifty_analyser.desk.groups import group, rank

# Phrases that call for attention whatever the type's usual price effect. Plain description, never a verdict.
RED_FLAGS = [
    ("auditor leaving", r"(resign\w*|cessation)[^.]{0,80}auditor|auditor[^.]{0,80}(resign|cessation)"),
    ("finance chief or CEO leaving", r"(resign\w*|cessation)[^.]{0,80}(chief (financial|executive) officer|\bcfo\b|\bceo\b|managing director)"
     r"|(chief (financial|executive) officer|\bcfo\b|\bceo\b|managing director)[^.]{0,80}(resign|cessation)"),
    ("shares pledged", r"(creat|invo|fresh)\w*[^.]{0,40}(\bpledge|encumbrance)|(\bpledge|encumbrance)[^.]{0,40}(creat|invo)\w*"),
    ("rating cut or default", r"downgrad|\bdefault\w*|rating watch (with )?negative|outlook[^.]{0,30}(revised|changed)[^.]{0,30}negative"),
    ("penalty, raid or fraud report", r"penalt|search and seizure|\braid\b|fraud|show cause|insolvency"),
]
_FLAGS = [(name, re.compile(pat, re.I)) for name, pat in RED_FLAGS]
# a phrase that says the thing did not happen, or was undone, is cut out before matching
_NOT = re.compile(r"\b(no|not|nil|without)\b[^.,;]{0,40}?(default\w*|penalt\w*|fraud|show cause|downgrad\w*|resign\w*)"
                  r"|(?<!press )(release|revocation|withdrawal|waiver|removal)(d| of)?\b[^.,;]{0,40}?(pledge\w*|encumbrance|penalt\w*|downgrade\w*)"
                  r"|fraud (prevention|risk)\w*|not received[^.,;]{0,40}show cause|pledge\w* (shares )?released", re.I)
# types folded away by default; everything else stays visible, whatever its score
FOLDED = ("routine paperwork", "analyst meet / presentation")


def flags(category: str, text: str) -> list[str]:
    hay = _NOT.sub(" ", f"{category}. {text}")
    return [name for name, rx in _FLAGS if rx.search(hay)]


def holidays(store: Store) -> set[str]:
    """Weekdays inside the stored index history on which there was no session."""
    if "holidays" not in store._cache:
        try:
            traded = store.sessions()
            days = pd.bdate_range(traded[0], traded[-1]).strftime("%Y-%m-%d")
            store._cache["holidays"] = set(days) - set(traded)
        except (NoData, IndexError):
            store._cache["holidays"] = set()
    return store._cache["holidays"]


def bucket(at: pd.Timestamp, closed: set[str] = frozenset()) -> str:
    minute = at.hour * 60 + at.minute
    if at.weekday() >= 5 or str(at.date()) in closed or not 9 * 60 + 15 <= minute < 15 * 60 + 30:
        return "outside hours"
    return "09:15-10:00" if minute < 600 else "10:00-13:30" if minute < 810 else "13:30-15:30"


def score(store: Store, g: str, at: pd.Timestamp) -> tuple[int | None, int]:
    """(share of past filings of this type and time of day followed by a busy bar, in %; the same share at any moment)."""
    impact = store.tables.get("impact")
    if not impact:
        return None, 0
    when = bucket(at, holidays(store))
    cell = next((r for r in impact["table"] if r["group"] == g and r["bucket"] == when), {})
    return cell.get("score"), impact["any_moment_score"]["outside hours" if when == "outside hours" else "in hours"]


def expected(store: Store, g: str, at: pd.Timestamp) -> str:
    """A2: what this type typically did, in words, with the spread and the count."""
    size = store.tables.get("size", {}).get(g, {})
    if bucket(at, holidays(store)) == "outside hours":
        x = size.get("overnight_first15", {})
        if "median" not in x:
            return "not enough history"
        return f"next open: first 15 min {times(x['median'])} usual range (n={x['n']})" if x.get("median", 0) >= 1.2 else "usually no visible effect"
    now, later = size.get("bar_plus_0", {}), size.get("bar_plus_3", {})
    if "median" not in now:
        return "not enough history"
    if now["median"] < 1.2:
        return f"usually no visible effect (n={now['n']})"
    # reports/card_checks.json (docs/SUPPORT_RULE.md): this one figure did not hold in 2025
    drift = " (4.4× in 2025)" if g == "results / board outcome" else ""
    tail = f"; {times(later['median'])} after 15 min{drift}" if "median" in later else ""
    return f"{times(now['median'])} usual range ({times(now['q25'])} to {times(now['q75'])}){tail} (n={now['n']})"


def cluster(docs: pd.DataFrame) -> list[dict]:
    """A10: filings of one company within 30 minutes of each other are one event, timed at its first filing and typed by
    its highest-ranked filing. A filing carrying a red flag keeps it on the event."""
    events: list[dict] = []
    last: dict[str, dict] = {}
    for r in docs.sort_values("at").itertuples():
        g, f = group(r.category), flags(r.category, r.text)
        e = last.get(r.symbol)
        if e is not None and r.at - e["until"] <= pd.Timedelta(minutes=30):
            e["until"] = r.at
            e["copies"] += 1
            e["flags"] = sorted(set(e["flags"]) | set(f))
            if rank(g) < rank(e["group"]):
                e.update(group=g, category=r.category, text=r.text, url=r.url, head=r.at)
            continue
        e = last[r.symbol] = {"symbol": r.symbol, "at": r.at, "until": r.at, "category": r.category, "text": r.text, "url": r.url,
                              "copies": 1, "group": g, "flags": f, "head": r.at}
        events.append(e)
    return events


def ranked(store: Store, docs: pd.DataFrame) -> list[dict]:
    """Events, scored; red flags first, then by score."""
    out = []
    for e in cluster(docs):
        e["score"], e["any"] = score(store, e["group"], e["at"])
        out.append(e)
    return sorted(out, key=lambda x: (bool(x["flags"]), x["score"] or 0, x["at"]), reverse=True)


def band(x: dict) -> str:
    if x["score"] is None:
        return "no score"
    word = "usual" if x["score"] < 1.5 * x["any"] else "above usual" if x["score"] < 3 * x["any"] else "far above usual"
    return f"{x['score']} vs {x['any']} · {word}"


def row(store: Store, x: dict) -> list:
    text = x["text"][:220] + ("…" if len(x["text"]) > 220 else "")
    what = x["group"] + (f" ({x['copies']} filings)" if x["copies"] > 1 else "") + (f", that one filed {x['head']:%H:%M}" if x["head"] != x["at"] else "") + (f" · {', '.join(x['flags'])}" if x["flags"] else "")
    url = x["url"] if str(x["url"]).startswith("https://") else None
    return [x["at"].strftime("%d %b %H:%M"), stock_link(x["symbol"]), band(x), what, expected(store, x["group"], x["at"]),
            {"text": text, "href": url} if url else text]


COLUMNS = ["Filed", "Stock", "Score", "Type", "What this type usually did", "Filing"]


def score_note(store: Store) -> str:
    check = store.tables.get("impact", {}).get("in hours", {})
    return ("Score: of past Nifty 50 filings of this type at this time of day (2022-24), the percentage followed by one of the busiest tenth "
            "of 5-minute bars (outside hours: a busy first 15 minutes next session), beside the same figure for any moment. "
            f"On 2025 filings it ranks them with AUC {check.get('auc', '–')} (0.5 is chance, n={check.get('n_check', 0)}). Measured on 58 large "
            "stocks; for others it is extrapolated. The type of filing carries the score; adding the time of day did not improve it. It says nothing about direction. Rule: docs/CATALOGUE_RULE.md.")


@card("impact", "Filings by likely impact", "News", "Every filing of a day, scored, with routine ones folded away.",
      "NSE announcements (stored); reports/catalogue_tables.json", (param("day", "Day", "", "date"), param("all", "Show routine", "no", "select", ["no", "yes"])))
def impact(store: Store, day: str = "", all: str = "no") -> dict:
    docs = store.filings()
    if not len(docs):
        raise NoData("No filings are stored up to now.")
    day = day or str(docs["at"].iloc[0].date())
    docs = docs[day_text(docs["at"]) == day]
    if not len(docs):
        raise NoData(f"No filings stored for {day}.")
    events = ranked(store, docs)
    loud = [x for x in events if x["flags"] or x["group"] not in FOLDED]
    shown = events if all == "yes" else loud
    return {"asof": day, "tiles": [["Filings", str(len(docs)), "as filed"], ["Events", str(len(events)), "repeats joined"],
                                   ["Folded away", str(len(events) - len(loud)), "routine paperwork and analyst meets"]],
            "tables": [table(COLUMNS, [row(store, x) for x in shown[:200]])], "notes": [score_note(store)]}


@card("flags", "Red flags", "News", "Auditor or finance chief leaving, pledges, rating cuts, penalties.",
      "NSE announcements (stored), phrase rules in desk/news.py", (param("days", "Days back", "14", "number", lo=1, hi=400), param("symbol", "Stock (optional)")))
def red_flags(store: Store, days="14", symbol: str = "") -> dict:
    from nifty_analyser.desk.core import number

    n = int(number(days, "Days back", 1, 400))
    docs = store.filings()
    docs = docs[docs["at"] >= store.now - pd.Timedelta(days=n)]
    if symbol.strip():
        docs = docs[docs.symbol == symbol_of(symbol)]
    found = [x for x in ranked(store, docs) if x["flags"]]
    found.sort(key=lambda x: x["at"], reverse=True)
    if not found:
        raise NoData(f"No red-flag phrases in the stored filings of the past {n} days.")
    return {"asof": str(store.filings()["at"].max().date()), "tables": [table(COLUMNS, [row(store, x) for x in found[:200]])],
            "notes": ["Found by fixed phrases in the category and headline, so some are routine once read. Open the filing before acting on it.",
                      "A release of a pledge is not flagged; anything inside the attached PDF is not read."]}
