"""The line under each forecast (F-024): a held-rate is quoted only once enough forecast dates are in."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_no_rate_before_enough_dates(tmp_path):
    source = (WEB / "explain.js").read_text()
    (tmp_path / "run.mjs").write_text(source[source.index("export function promiseLine"):] + """
const c = (n_dates, observed, state) => ({claims: [{claim: "x", promised: 0.9, dates_needed: 30, n_dates, observed, state}]});
console.log(JSON.stringify([promiseLine(c(15, null, "not_yet"), "x"), promiseLine(c(12, 0.99, "kept"), "x"), promiseLine(c(31, 0.884, "kept"), "x"), promiseLine(null, "x")]));""")
    out = json.loads(subprocess.run(["node", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert out[0] == "Live record: 15 forecast dates of the 30 needed. Too early to judge." and "%" not in out[1]
    assert out[2] == "Live record: held 88% over 31 forecast dates; 90% was the aim." and out[3] == "No live record is kept for this figure."
