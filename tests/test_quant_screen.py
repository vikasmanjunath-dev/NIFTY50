"""The table lists current names in name order with their class, and the page sorts and exports it (T-235)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from nifty_analyser.ops.quant_api import screen_table

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser/web"
VALUES = {"as_of": "2026-12-24", "stocks": {"NSE:TCS": {"beta": {"value": 0.8}}, "NSE:INFY": {"company": {"pe": 20.0}}, "NSE:HDFC": {}}}


def test_current_names_in_name_order():
    t = screen_table(VALUES)
    assert [r["symbol"] for r in t["rows"]] == ["INFY", "TCS"]                # HDFC has left the index
    keys = [c["key"] for c in t["columns"]]
    assert t["rows"][0]["values"][keys.index("pe")] == 20.0 and t["rows"][1]["values"][keys.index("beta")] == 0.8
    assert all(c["kind"] in ("FACT", "ESTIMATE", "FORECAST") for c in t["columns"])


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_sorting_keeps_missing_values_last_and_csv_carries_the_date(tmp_path):
    for name in ("quant.js", "ui.js", "explain.js"):
        (tmp_path / name).write_text((WEB / name).read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    rows = [{"symbol": "B", "values": [2]}, {"symbol": "A", "values": [None]}, {"symbol": "C", "values": [1]}]
    script = f'''import {{ sortRows, screenRows }} from "./quant.js";
const rows = {json.dumps(rows)}, t = {{ columns: [{{ key: "beta" }}], as_of: "2030-01-01" }};
console.log(JSON.stringify([sortRows(rows, -1, false).map((r) => r.symbol), sortRows(rows, 0, false).map((r) => r.symbol),
  sortRows(rows, 0, true).map((r) => r.symbol), screenRows(t, rows.slice(0, 1))]));'''
    (tmp_path / "run.js").write_text(script)
    out = json.loads(subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert out == [["A", "B", "C"], ["C", "B", "A"], ["B", "C", "A"], [["stock", "beta", "as_of"], ["B", 2, "2030-01-01"]]]
