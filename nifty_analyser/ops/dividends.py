"""Rupee estimate of announced dividends on holdings (F-407). Only "Rs N Per Share" is read; anything else is named, never guessed."""
from __future__ import annotations

import re

AMOUNT = re.compile(r"\bR[se]\.?\s*(\d+(?:\.\d+)?)\s*/?-?\s*Per Share", re.IGNORECASE)


def per_share(detail: str) -> float | None:
    """Rupees a share, adding up several amounts in one notice; None for a percentage or other wording."""
    found = [float(x) for x in AMOUNT.findall(detail)]
    return sum(found) if found else None


def estimate(events: list[dict], shares: dict[str, float]) -> dict:
    """`events` are calendar rows; `shares` maps id to shares held (None where no price is stored)."""
    total, counted, left = 0.0, 0, []
    for e in events:
        if e["kind"] != "ex_date" or e["id"] not in shares or "dividend" not in e["detail"].lower():
            continue
        amount, held = per_share(e["detail"]), shares[e["id"]]
        if amount is None or held is None:
            left.append(f"{e['symbol']} ({e['date']})")
        else:
            total, counted = total + amount * held, counted + 1
    return {"total": round(total), "counted": counted, "not_counted": left}


def for_holdings(events: list[dict], holdings: dict[str, float], closes: dict[str, float], current, covered: set[str]) -> dict:
    """`holdings` is {id: rupees}. Matched on the symbol traded now (`current`), so either id of a renamed company counts.
    The calendar knows ex-dates for `covered` symbols only; other holdings are named, not silently read as paying nothing (B-326)."""
    held: dict[str, float] = {}
    for i, rupees in holdings.items():
        held[current(i)] = held.get(current(i), 0.0) + rupees
    shares = {s: v / closes[s] if s in closes else None for s, v in held.items()}
    return {**estimate([{**e, "id": e["symbol"]} for e in events], shares), "not_covered": sorted(set(held) - covered)}
