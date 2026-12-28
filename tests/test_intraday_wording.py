import re
from pathlib import Path

import pytest

from appsource import app_source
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
    files = [p for p in WEB.glob("*.js") if re.search(r"intraday|i500|desk", p.name)]   # none exist before M17; the planted test above proves the scan
    for p in files:
        assert w.banned(w.js_strings(p.read_text())) == [], p.name


def test_intraday_page_is_routed_cached_and_uses_only_the_documented_endpoints():
    import re
    app, sw, page = app_source(), (WEB / "sw.js").read_text(), (WEB / "intraday.js").read_text()
    assert "intraday" in app.split("const routes")[1].split("}")[0] and "/static/intraday.js" in sw
    used = set(re.findall(r"/api/i500/([a-z.]+)", page))
    assert used <= {"health", "breadth", "play", "scan", "scan.csv", "scans", "replay"}, used                      # read-only routes only
    assert not re.search(r"method\s*:\s*[\"'](POST|PUT|DELETE|PATCH)", page, re.I)
