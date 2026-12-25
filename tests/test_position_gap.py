"""The position-size card says how often an overnight gap alone exceeded the chosen distance (T-276)."""
import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from nifty_analyser.ops.web import overnight_gaps
from appsource import app_source

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser/web"


def test_gaps_are_open_against_the_previous_close():
    bars = pd.DataFrame({"open": [100.0, 103.0, 99.0, None], "close": [100.0, 100.0, 101.0, 102.0]})
    assert overnight_gaps(bars) == [0.01, 0.03]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_the_share_beyond_the_distance(tmp_path):
    for name in ("size.js", "ui.js"):
        (tmp_path / name).write_text((WEB / name).read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "run.js").write_text('import { gapShare } from "./size.js"; console.log(JSON.stringify([gapShare([0.01, 0.02, 0.03, 0.04], 0.025), gapShare([], 0.1)]));')
    out = subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [0.5, None]
    assert "sizeCard(price, d.next_range.high, asOf, d.overnight_gaps)" in app_source()
