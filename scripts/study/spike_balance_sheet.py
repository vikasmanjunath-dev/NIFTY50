"""Spike T-308: a balance sheet from half-yearly XBRL. Reads files already on disk and fetches nothing, because
the exchange's terms forbid automated collection (reports/spike_balance_sheet.md).

Put instance files you are entitled to hold in data/raw/xbrl_manual/, then run. The tag names are assumed from
Ind AS naming and have not been checked against a real filing.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "data" / "raw" / "xbrl_manual"
WANTED = ("Assets", "Equity", "Liabilities", "CurrentAssets", "CurrentLiabilities", "CashAndCashEquivalents",
          "BorrowingsCurrent", "BorrowingsNoncurrent", "EquityShareCapital")


def balance_sheet(xml: str) -> dict[str, float]:
    """Company-wide figures at the latest instant that states total assets; empty if there is none."""
    dates = {}
    for name, body in re.findall(r'<(?:xbrli:)?context id="([^"]+)"[^>]*>(.*?)</(?:xbrli:)?context>', xml, re.S):
        instant = re.search(r"instant>\s*([\d-]+)", body)
        if instant and "Member" not in body:
            dates[name] = instant.group(1)
    facts = {}
    for tag, attrs, text in re.findall(r"<(?:in-bse-fin|in-capmkt):(\w+)(\s[^>]*)>\s*(-?[\d.]+)\s*<", xml):
        context = re.search(r'contextRef="([^"]+)"', attrs)
        if tag in WANTED and context and context.group(1) in dates:
            facts.setdefault(dates[context.group(1)], {})[tag] = float(text)
    stated = [day for day, values in facts.items() if "Assets" in values]
    return facts[max(stated)] if stated else {}


def balances(sheet: dict[str, float]) -> bool | None:
    """Assets equal equity plus liabilities within 0.5%; None if one of the three is missing."""
    if not {"Assets", "Equity", "Liabilities"} <= sheet.keys():
        return None
    return abs(sheet["Assets"] - sheet["Equity"] - sheet["Liabilities"]) <= 0.005 * abs(sheet["Assets"])


def main() -> None:
    files = sorted(FOLDER.glob("*.xml")) if FOLDER.is_dir() else []
    for path in files:
        sheet = balance_sheet(path.read_text(errors="replace"))
        print(f"{path.name}: {len(sheet)}/{len(WANTED)} fields, balances={balances(sheet)} {sheet}")
    if not files:
        print(f"null: 0 of 10 companies parsed, no XBRL file in {FOLDER.relative_to(ROOT)}/")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
