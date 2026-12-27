"""Place of the last close in the past year's closes (F-005): 0 to 1, or nothing with under 200 sessions."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_place_is_between_low_and_high_or_absent(tmp_path):
    source = (WEB / "stock.js").read_text()
    body = source[source.index("export function yearPlace"):source.index("const rupees")]
    short = [["d", i] for i in range(199)]
    prices = [["d", 100 + i % 50] for i in range(260)] + [["last", 149]]
    (tmp_path / "run.mjs").write_text(f"{body}\nconsole.log(JSON.stringify([yearPlace({json.dumps(short)}), yearPlace({json.dumps(prices)})]));")
    none, place = json.loads(subprocess.run(["node", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert none is None and (place["low"], place["high"], place["at"], place["sessions"], place["as_of"]) == (100, 149, 1, 252, "last")
