"""The balance sheet spike (T-308) reads only company-wide figures at the latest date."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "study"))
from spike_balance_sheet import balance_sheet, balances


def _context(name, day, extra=""):
    return f'<xbrli:context id="{name}">{extra}<xbrli:instant>{day}</xbrli:instant></xbrli:context>'


def test_latest_company_wide_figures():
    xml = (_context("now", "2026-09-30") + _context("before", "2026-03-31")
           + _context("segment", "2026-09-30", "<xbrldi:explicitMember>x</xbrldi:explicitMember>")
           + "".join(f'<in-capmkt:{tag} contextRef="{ref}">{value}</in-capmkt:{tag}>' for tag, ref, value in (
               ("Assets", "now", 100), ("Equity", "now", 60), ("Liabilities", "now", 40),
               ("Assets", "before", 90), ("Assets", "segment", 7))))
    sheet = balance_sheet(xml)
    assert sheet == {"Assets": 100.0, "Equity": 60.0, "Liabilities": 40.0}
    assert balances(sheet) is True
    assert balances({"Assets": 100.0}) is None
    assert balance_sheet("<xbrl/>") == {}
