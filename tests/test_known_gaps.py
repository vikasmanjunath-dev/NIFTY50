"""Halted pending forecasts, a missing corporate actions file and an ambiguous pasted amount."""
import json
import shutil
import subprocess
from types import SimpleNamespace

import pytest

from appsource import WEB
from nifty_analyser.ops.web import WebData


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_compact_comma_lines_are_refused_not_guessed():
    source = (WEB / "portfolio.js").read_text()
    code = source[source.index("function parseHoldings"):source.index("// Watched stocks not yet held")]
    code += """const r = parseHoldings("INFY,10,150\\nINFY,1,00,000\\nINFY, 10,150\\nTCS 1,00,000\\nTCS,500", new Map([["INFY","a"],["TCS","b"]]));
console.log(JSON.stringify([[...r.found], r.unclear]));"""
    out = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout)
    assert out == [[["a", 10150], ["b", 100500]], ["INFY,10,150", "INFY,1,00,000"]]


def test_missing_actions_file_is_listed_and_not_read_as_no_actions(tmp_path):
    data = WebData(SimpleNamespace(now_fn=lambda: __import__("datetime").datetime(2026, 12, 26)), processed=tmp_path, raw=tmp_path, reports=tmp_path)
    named = lambda: [s for s in data.freshness() if s["source"].startswith("Corporate actions")]
    assert data.actions() is None and named()[0]["late"]
    (tmp_path / "corporate_actions.json").write_text("[]")
    assert data.actions() == [] and not named()


def test_calendar_says_when_ex_dates_cannot_be_listed(tmp_path):
    data = WebData(SimpleNamespace(now_fn=lambda: __import__("datetime").datetime(2026, 12, 26)), processed=tmp_path, raw=tmp_path, reports=tmp_path)
    assert data.calendar()["actions_missing"]
    (tmp_path / "corporate_actions.json").write_text("[]")
    assert not data.calendar()["actions_missing"]
