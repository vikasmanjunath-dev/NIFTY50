"""The portfolio workbench keeps the keyboard where it was and edits amounts in place (T-277)."""
import json
import shutil
import subprocess

import pytest

from nifty_analyser.ops.web import WEB_DIR

PAGE = (WEB_DIR / "portfolio.js").read_text()


def test_removing_a_holding_moves_focus_to_the_next_one():
    assert "(left[Math.min(at, left.length - 1)] || pick).focus()" in PAGE


def test_amounts_are_edited_in_place_with_named_controls():
    assert '"aria-label": `Rupees in ${symbols.get(id)}`' in PAGE and '"aria-label": `Remove ${symbols.get(id)}`' in PAGE


def test_the_module_is_cached_with_the_app():
    assert '"/static/portfolio.js"' in (WEB_DIR / "sw.js").read_text()


def test_report_tables_scroll_inside_their_own_focusable_box():
    """A table wider than a 375 px screen must not widen the page, and the keyboard must be able to scroll it."""
    assert 'h("div", { class: "card", tabindex: "0", role: "region"' in PAGE


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_sector_weights_and_the_largest_holding():
    source = PAGE
    a = source.index("function weights(")
    script = source[a:source.index("\n}\n", a) + 3] + 'console.log(JSON.stringify(weights([["a",300],["b",500],["c",200]], new Map([["a","IT"],["c","IT"]]))));'
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == {"sectors": [["IT", 500, 0.5], ["Sector not known", 500, 0.5]], "top": ["b", 0.5]}


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_stocks_missing_from_a_holdings_file_are_named_not_removed():
    a = PAGE.index("const notInFile = ")
    script = PAGE[a:PAGE.index("\n", a)] + 'console.log(JSON.stringify(notInFile(new Map([["a",1],["b",2],["gone",3]]), {a: 5}, new Set(["a","b"]))));'
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == ["b"]
    assert '"Remove these"' in PAGE
