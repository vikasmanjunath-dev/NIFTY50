import re
from pathlib import Path

import pytest

from nifty_analyser.ops import wording as w

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"


def test_advice_words_are_caught_and_ordinary_words_are_not():
    assert w.banned("Strong BUY, target 120, set a stop loss") == ["buy", "stop loss", "target"]
    assert w.banned("buyers and sellers, a targeted check, tipping point, entry price") == []


def test_a_bare_number_or_a_bad_interval_is_refused():
    assert w.stat(0.62, 412, 0.55, 0.68) == "0.62 (interval 0.55 to 0.68, n=412)"
    for args in ((0.62, 0, 0.5, 0.7), (0.62, None, 0.5, 0.7), (0.62, 10, None, 0.7), (0.9, 10, 0.5, 0.7)):
        with pytest.raises(ValueError):
            w.stat(*args)


def test_the_scanner_catches_a_planted_advice_word_in_javascript():
    assert w.banned(w.js_strings('h("b", {}, "Buy now"); const k = "ok";')) == ["buy"]
    assert w.banned(w.js_strings("const buyers = 1; h('p', {}, `Range clock`)")) == []


def test_intraday_front_end_files_use_no_advice_words():
    files = [p for p in WEB.glob("*.js") if re.search(r"intraday|i500", p.name)]   # none exist before M17; the planted test above proves the scan
    for p in files:
        assert w.banned(w.js_strings(p.read_text())) == [], p.name
