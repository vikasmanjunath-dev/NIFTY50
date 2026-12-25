"""Spike T-311: insider trade disclosures. Counts what the announcements already on disk say; fetches nothing
(reports/spike_insider.md). Titles only: no names, quantities or prices.
"""
from __future__ import annotations

from spike_shareholding import count_announcements

PATTERNS = {"trading window notices": r"trading window",
            "trades by insiders (Regulation 7(2) or 'insider trad')": r"regulation 7 ?\(2\)|insider trad(?:e|es)\b",
            "takeover-regulation disclosures": r"takeover|\bsast\b"}

if __name__ == "__main__":
    count_announcements(PATTERNS)
