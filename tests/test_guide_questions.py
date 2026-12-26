"""The guide answers the six questions (T-293): each with a meaning, a limit and the reader's own figures or a plain statement that there are none."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from nifty_analyser.ops import wording
from appsource import app_source

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"
GUIDE = (WEB / "guide.js").read_text()
KEYS = ["move", "loss", "cause", "unusual", "coming", "together"]


def test_the_six_questions_are_there_each_with_a_limit():
    assert re.findall(r'\{ key: "(\w+)", question:', GUIDE) == KEYS
    assert GUIDE.count("    not: \"") == len(KEYS)
    for start in ("How far can it move", "How much can I lose", "What moves it", "Is today unusual", "What is coming", "What do my holdings do together"):
        assert f'question: "{start}' in GUIDE


def test_no_advice_words():
    assert wording.banned(wording.js_strings(GUIDE)) == []


def test_the_app_routes_to_it_and_the_shell_caches_it():
    app = app_source()
    assert "guidePage(get)" in app and "const GUIDE" not in app
    assert '"/static/guide.js"' in (WEB / "sw.js").read_text()


def _own(held, data):
    plain = lambda name: (WEB / name).read_text().replace("\nexport ", "\n")
    body = plain("guide.js")
    script = (plain("ui.js") + body[body.index("const QUESTIONS"):body.index("async function guidePage")]
              + f"\nconsole.log(JSON.stringify(own({json.dumps(held)}, {json.dumps(data)})));")
    return json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_own_numbers_are_shown_where_the_app_has_them_and_said_to_be_missing_where_not():
    overview = {"status": "OK", "data_date": "2026-01-09", "rows": [{"id": "NSE:INFY", "symbol": "INFY", "h5": {"move_low_90": -0.04, "move_high_90": 0.05}}]}
    nothing = _own([], {"overview": overview})
    assert sorted(nothing) == sorted(KEYS) and all("Add your holdings" in v[0] for v in nothing.values())

    partial = _own([["NSE:INFY", 1000]], {"overview": overview, "mix": None, "changes": None, "calendar": None})
    assert partial["move"] == ["INFY: −4.0% to +5.0% over 5 sessions, 9 times in 10 (to 2026-01-09)."]
    assert all(partial[k] == ["Not available for your holdings in this copy of the app."] for k in KEYS[1:])

    mix = {"used": ["NSE:INFY"], "left_out": [], "as_of": "2026-01-09", "horizon_days": 5, "typical_move_rupees": 30, "amount": 1000,
           "loss_95": {"rupees": 55}, "replays": [], "effective_bets": 1.0, "overlap": None,
           "day": {"rupees": {"total": -20, "market": -15, "sector": -2, "own": -3}}}
    changes = {"covers": 1.0, "as_of": "2026-01-09", "items": []}
    calendar = {"days": 45, "events": [{"id": "NSE:INFY", "symbol": "INFY", "date": "2026-01-20", "kind": "ex_date"}, {"id": "NSE:TCS", "symbol": "TCS", "date": "2026-01-21", "kind": "results"}]}
    full = _own([["NSE:INFY", 1000]], {"overview": overview, "mix": mix, "changes": changes, "calendar": calendar})
    assert "±₹30 on ₹1,000" in full["move"][1] and "₹55" in full["loss"][0]
    assert "−₹20: market −₹15, sectors −₹2" in full["cause"][0]
    assert full["unusual"] == ["Nothing held passed the thresholds on 2026-01-09."]
    assert full["coming"] == ["2026-01-20: INFY, ex date."]
    assert "like 1.0 independent" in full["together"][0]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_every_mix_answer_names_what_it_leaves_out():
    overview = {"status": "OK", "data_date": "2026-01-09", "rows": [{"id": "NSE:INFY", "symbol": "INFY"}]}
    mix = {"used": ["NSE:INFY"], "left_out": ["NSE:X"], "horizon_days": 5, "typical_move_rupees": 1, "amount": 10, "as_of": "d", "effective_bets": 1,
           "loss_95": {"rupees": 2}}
    out = _own([["NSE:INFY", 10], ["NSE:X", 5], ["NSE:GONE", 5]], {"overview": overview, "mix": mix, "changes": None, "calendar": None})
    for key in ("move", "loss", "together"):
        assert any("GONE" in line and "X" in line for line in out[key]), key


def test_the_panels_say_what_they_leave_out():
    quant, portfolio = (WEB / "quant.js").read_text(), (WEB / "portfolio.js").read_text()
    changes = quant[quant.index("function changesSection"):quant.index("const inr")]
    assert "c.covers < 0.999" in changes and "beta_covers" in quant and "d.after.left_out" in quant
    assert portfolio.count("uncovered(") >= 3
