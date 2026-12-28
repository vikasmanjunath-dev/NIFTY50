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
