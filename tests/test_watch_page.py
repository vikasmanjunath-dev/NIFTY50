"""F-206: the watchlist table's moves and its ordering (missing values last either way)."""
import json
import shutil
import subprocess

import pytest

from appsource import app_source


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_moves_and_ordering():
    source = app_source()
    a = source.index("const moveOver")
    b = source.index("function orderRows(")
    script = source[a:source.index("\n", a)] + "\n" + source[b:source.index("\n}\n", b) + 3] + """
const p = [["a",100],["b",110],["c",99]], rows = [{sort:["B",null]},{sort:["A",2]},{sort:["C",1]}];
console.log(JSON.stringify([moveOver(p,1), moveOver(p,3), orderRows(rows,1,false).map(r=>r.sort[0]), orderRows(rows,1,true).map(r=>r.sort[0])]));"""
    one, none, up, down = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert one == pytest.approx(-0.1) and none is None and up == ["C", "A", "B"] and down == ["A", "C", "B"]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_compare_takes_up_to_four_and_old_pairs_still_work():
    source = app_source()
    a = source.index("function compared(")
    script = source[a:source.index("\n}\n", a) + 3] + """
const ids = [..."ABCDE"];
console.log(JSON.stringify([compared("C,B", ids), compared("C", ids), compared("", ids), compared("E,E,x,D,C,B,A", ids)]));"""
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [["C", "B"], ["C", "A"], ["A", "B"], ["E", "D", "C", "B"]]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_a_refresh_run_says_how_long_it_took():
    source = app_source()
    a = source.index("function runLength(")
    script = source[a:source.index("\n}\n", a) + 3] + """
console.log(JSON.stringify([runLength({started: "2026-11-28T18:45:15", finished: "2026-11-28T18:48:18"}), runLength({started: "x"})]));"""
    assert json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout) == [" · took 3 min", ""]


def test_latest_filing_comes_from_the_stock_itself():
    """B-308: one newest-100 list shared by every starred stock left quieter ones with no latest filing."""
    source = app_source()
    page = source[source.index("async function myWatch("):source.index("function orderRows(")]
    assert "d.filings?.[0]" in page and "/api/filings" not in page


def test_stars_beyond_the_sixty_listed_are_said_to_be_left_out():
    """B-329: Nifty 500 stars can take the list past 60, and the rest vanished without a word."""
    source = app_source()
    page = source[source.index("async function myWatch("):source.index("function orderRows(")]
    assert "watch.size > ids.length" in page and "${watch.size - ids.length} more are not." in page
