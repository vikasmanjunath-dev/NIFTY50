"""Filing types used by the desk. The list is the one scripts/study/run_catalogue_tables.py measured under docs/CATALOGUE_RULE.md;
a test keeps the two identical."""
from __future__ import annotations

import re

# highest rank first
GROUPS = [("results / board outcome", r"financial result|outcome of board"), ("order / contract", r"order[s]?/contract|bagging|receiving of order"),
          ("regulatory / legal", r"action\(s\)|litigation|dispute|penalt|news verification|clarification|rumour"),
          ("acquisition / deal", r"acqui|amalgam|merger|sale or disposal|joint venture|agreement|arrangement"),
          ("management change", r"appoint|resign|cessation|change in (?:management|director|auditor)"), ("credit rating", r"credit rating"),
          ("press release", r"press release"), ("analyst meet / presentation", r"analyst|investor (?:meet|presentation)|con\. call"),
          ("routine paperwork", r"loss of share|newspaper|trading window|certificate|esop|esps|allotment")]
OTHER = "other / general updates"
_COMPILED = [(name, re.compile(pat)) for name, pat in GROUPS]


def group(category: str | None) -> str:
    text = str(category or "").lower()
    return next((name for name, pat in _COMPILED if pat.search(text)), OTHER)


def rank(name: str) -> int:
    return next((i for i, (g, _) in enumerate(GROUPS) if g == name), len(GROUPS))
