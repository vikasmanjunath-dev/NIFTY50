"""New-since-last-visit filings (T-287)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SOURCE = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "web" / "filings.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_only_filings_not_shown_before_are_new():
    code = SOURCE[SOURCE.index("const filingKey"):SOURCE.index("async function sinceLastVisit")].replace("export ", "")
    item = lambda date, text: {"symbol": "A", "date": date, "text": text}
    old, new = [item("2027-01-01", "a")], [item("2027-01-02", "c"), item("2027-01-01", "b"), item("2027-01-01", "a")]
    code += f"const one = newSince({json.dumps(old)}, null); const two = newSince({json.dumps(new)}, one.seen);"
    code += "console.log(JSON.stringify([one.fresh.length, two.fresh.map((x) => x.text), newSince(" + json.dumps(new) + ", two.seen).fresh.length]));"
    assert json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout) == [0, ["c", "b"], 0]


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_a_newly_starred_stock_brings_no_backlog_and_only_covered_ids_are_sent():
    code = SOURCE[SOURCE.index("const filingKey"):SOURCE.index("async function sinceLastVisit")].replace("export ", "")
    item = lambda iid, date: {"id": iid, "symbol": iid, "date": date, "text": date}
    code += f"const one = sinceMine({json.dumps([item('A', '2027-01-01')])}, null, ['A']);"
    code += f"const two = sinceMine({json.dumps([item('B', '2027-01-05'), item('A', '2027-01-03')])}, one.seen, ['A', 'B']);"
    code += f"const three = sinceMine({json.dumps([item('B', '2027-01-06')])}, two.seen, ['A', 'B']);"
    code += "console.log(JSON.stringify([two.fresh.map((x) => x.id), three.fresh.map((x) => x.id), myIds(['B'], new Set(['A','B','Z']), new Set(['A','B']))]));"
    assert json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout) == [["A"], ["B"], ["B", "A"]]


def test_a_nifty_500_stock_can_be_starred_and_is_listed():
    web = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"
    assert 'd.symbol, " ", star(id))' in (web / "market500.js").read_text()
    lists = (web / "lists.js").read_text()
    assert "/api/m500/stock/" in lists and "Outside the Nifty 50" in lists and " star }" in lists.split("\n")[4]
