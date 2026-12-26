"""Spike T-311: insider trade disclosures. Counts what the announcements already on disk say; fetches nothing
(reports/spike_insider.md). Titles only: no names, quantities or prices.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / d) for d in ("", "study", "oneoff")]
from spike_shareholding import count_announcements

PATTERNS = {"trading window notices": r"trading window",
            "trades by insiders (Regulation 7(2) or 'insider trad')": r"regulation 7 ?\(2\)|insider trad(?:e|es)\b",
            "takeover-regulation disclosures": r"takeover|\bsast\b"}

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    count_announcements(PATTERNS)
