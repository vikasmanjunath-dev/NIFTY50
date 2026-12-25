"""The portfolio workbench keeps the keyboard where it was and edits amounts in place (T-277)."""
from nifty_analyser.ops.web import WEB_DIR

PAGE = (WEB_DIR / "portfolio.js").read_text()


def test_removing_a_holding_moves_focus_to_the_next_one():
    assert "(left[Math.min(at, left.length - 1)] || pick).focus()" in PAGE


def test_amounts_are_edited_in_place_with_named_controls():
    assert '"aria-label": `Rupees in ${symbols.get(id)}`' in PAGE and '"aria-label": `Remove ${symbols.get(id)}`' in PAGE


def test_the_module_is_cached_with_the_app():
    assert '"/static/portfolio.js"' in (WEB_DIR / "sw.js").read_text()
