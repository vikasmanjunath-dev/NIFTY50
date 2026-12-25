"""The long-term investor view (T-300) and the glossary."""
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"


def test_every_intraday_link_and_panel_is_hidden_in_the_long_term_view():
    for path in WEB.glob("*.js"):
        if path.name == "intraday.js":
            continue
        for line in path.read_text().splitlines():
            if 'href: "#/intraday"' in line or "...intradayPanel(" in line or "(intradayPanel(" in line or "&& intradayPanel(" in line:
                assert "longTerm()" in line, f"{path.name}: {line.strip()}"


def test_the_guide_offers_the_view_and_explains_the_long_term_words():
    guide = (WEB / "guide.js").read_text()
    assert "setLongTerm(e.target.checked)" in guide
    for term in ("P/E", "Dividend yield", "Drawdown", "Beta", "Correlation"):
        assert f'["{term}' in guide
