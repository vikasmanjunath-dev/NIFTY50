"""The Nifty 500 stock page offers the limit and journal links the Nifty 50 page has (F-605)."""
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"


def test_m500_page_reuses_the_links():
    assert "export function ownLinks(id)" in (WEB / "stock.js").read_text()
    page = (WEB / "market500.js").read_text()
    assert 'import { ownLinks } from "./stock.js";' in page and "ownLinks(`NSE:${d.symbol}`)" in page
