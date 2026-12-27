"""Filing types used by the desk: the exchange's category (and, for vague ones, the headline) mapped to a short type name.
The same mapping builds the base rates (scripts/study/desk_baselines.py) and reads them, so they cannot drift apart."""
from __future__ import annotations

import re

# first match wins
GROUPS = [
    ("results", r"financial result|outcome of board"),
    ("order or contract", r"\border|contract|bagging"),
    ("acquisition or deal", r"acqui|amalgam|merger|sale or disposal|joint venture|agreement"),
    ("regulatory or legal", r"action\(s\)|litigation|dispute|penalt|news verification|clarification"),
    ("management change", r"appoint|resign|cessation|change in (management|director)"),
    ("credit rating", r"credit rating"),
    ("press release", r"press release"),
    ("analyst or investor meet", r"analyst|investor (meet|presentation)|con\. call"),
    ("routine paperwork", r"loss of share|newspaper|trading window|certificate|esop|esps|allotment"),
]
OTHER = "general update"
_COMPILED = [(name, re.compile(pat)) for name, pat in GROUPS]


def group(category: str | None) -> str:
    text = str(category or "").lower()
    return next((name for name, pat in _COMPILED if pat.search(text)), OTHER)
