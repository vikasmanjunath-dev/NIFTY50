"""Cmd-K jump (F-030): Nifty 50 symbols and old names, then the other 500, then page names."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source
from nifty_analyser.ops.listing import names


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_matches(tmp_path):
    source = (WEB / "app.js").read_text()
    start = source.index("export function jumpMatches")
    fn = source[start:source.index("\n}\n", start) + 3].replace("export ", "")
    script = "const oldName = (id) => id.split(':').pop();\n" + fn + """const rows = [{id: "NSE:INFY", symbol: "INFY"}, {id: "NSE:TATAMOTORS", symbol: "TMPV"}], pages = [["Calendar", "calendar"]];
const to = (q) => jumpMatches(q, rows, ["INFY", "INFOBEAN"], pages).map((m) => m[1]);
console.log(JSON.stringify([to("inf"), to("tatam"), to("calend"), to("")]));"""
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [["#/stock/NSE%3AINFY", "#/m500/INFOBEAN"], ["#/stock/NSE%3ATATAMOTORS"], ["#/calendar"], ["#/stock/NSE%3AINFY", "#/stock/NSE%3ATATAMOTORS"]]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_recently_viewed_come_first_when_nothing_is_typed():
    source = app_source()
    piece = lambda start: source[source.index(start):source.index("\n}\n", source.index(start)) + 3]
    script = "const oldName = (id) => id.split(':').pop();\n" + piece("function renamed(") + piece("function jumpMatches(") + """
const rows = ["A","B","C"].map((s) => ({symbol: s, id: "NSE:" + s}));
console.log(JSON.stringify(jumpMatches("", rows, [], [], {}, 8, ["NSE:C","NSE:B"]).map((x) => x[0])));"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == ["C", "B", "A"]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_company_names_match_by_word_prefix():
    source = app_source()
    piece = lambda start: source[source.index(start):source.index("\n}\n", source.index(start)) + 3]
    script = "const oldName = (id) => id.split(':').pop();\n" + piece("function renamed(") + piece("function jumpMatches(") + """
const rows = [{symbol: "INFY", id: "NSE:INFY"}], names = {INFY: "Infosys Limited", SBIN: "State Bank of India"};
const to = (q) => jumpMatches(q, rows, ["SBIN"], [], {}, 8, [], names).length;
console.log(JSON.stringify(["infosys", "state bank", "tate", "in"].map(to)));"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == [1, 1, 0, 1]


def test_names_come_from_the_exchange_list(tmp_path):
    assert names(tmp_path) == {}
    (tmp_path / "equity_list.csv").write_text("SYMBOL,NAME OF COMPANY, SERIES\nSBIN,State Bank of India,EQ\n")
    assert names(tmp_path) == {"SBIN": "State Bank of India"}


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_every_web_module_parses():
    for path in WEB.glob("*.js"):
        kind = [] if path.name == "sw.js" else ["--input-type=module"]
        done = subprocess.run(["node", *kind, "--check"], input=path.read_text(), capture_output=True, text=True)
        assert done.returncode == 0, f"{path.name}: {done.stderr[:300]}"
