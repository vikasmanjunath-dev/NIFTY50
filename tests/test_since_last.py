"""Since your last visit (F-011): silent on a first visit and when nothing changed; lists only what is new."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_only_new_things_are_listed(tmp_path):
    source = (WEB / "common.js").read_text()
    start = source.index("export function sinceLast")
    fn = source[start:source.index("\n}\n", start) + 3]
    (tmp_path / "run.mjs").write_text(fn + """const f = [{id: "a", symbol: "A", date: "2026-01-01", category: "Updates", text: "x"}];
const first = sinceLast(null, "2026-01-01", f, []);
const same = sinceLast(first.now, "2026-01-01", f, []);
const later = sinceLast(first.now, "2026-01-02", [{id: "a", symbol: "A", date: "2026-01-02", category: "Financial Results", text: "q"}, ...f],
  [{id: "a", symbol: "A", date: "2026-01-09", kind: "ex_date"}]);
console.log(JSON.stringify([first.lines, same.lines, later.lines]));""")
    first, same, later = json.loads(subprocess.run(["node", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert first == same == [] and later == ["New market data: to 2026-01-02, was 2026-01-01.", "Results filings: A.",
                                              "1 new filing from your names.", "A: ex date on 2026-01-09."]
