import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_position_size_arithmetic_cap_and_bad_input():
    source = (ROOT / "nifty_analyser" / "web" / "size.js").read_text()
    function = source[source.index("export function sizeFor"): source.index("const rupees")].replace("export ", "")
    script = function + """
const base = {risk: 1000, multiple: 1, price: 100, spread: Math.log(1.02), capital: 0};
const a = sizeFor(base), b = sizeFor({...base, capital: 20000}), c = sizeFor({...base, multiple: 2});
console.log(JSON.stringify([a.shares, Math.round(a.atRisk), a.capped, b.shares, b.capped, c.shares,
  sizeFor({...base, risk: 0}), sizeFor({...base, spread: NaN}), sizeFor({...base, price: -1}), sizeFor({...base, risk: 1}).shares]));"""
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [500, 1000, False, 200, True, 250, None, None, None, 0]


def test_hosted_export_never_contains_the_calculator(tmp_path):
    from export_static import copy_web, public_stock

    (tmp_path / "size.js").write_text("old copy")
    copy_web(tmp_path)
    assert (tmp_path / "app.js").exists() and not (tmp_path / "size.js").exists()
    assert public_stock({"next_range": {"high": 0.03}})["next_range"] is None  # so the page never asks for it
    app = (tmp_path / "stock.js").read_text()
    assert 'import("./size.js")' in app and 'from "./size.js"' not in app  # loaded on demand only
    assert "size.js" not in (tmp_path / "sw.js").read_text()
