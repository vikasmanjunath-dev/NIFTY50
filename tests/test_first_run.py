"""First-run list (F-010): ticks from real state, stays dismissed, never appears for someone who already had holdings."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_who_sees_the_list(tmp_path):
    source = (WEB / "common.js").read_text()
    start = source.index("export function firstSteps")
    fn = source[start:source.index("\n}\n", start) + 3]
    (tmp_path / "run.mjs").write_text(fn + """const done = (s) => s && s.map((x) => x[1]);
console.log(JSON.stringify([done(firstSteps({}, 0, 0)), firstSteps({}, 0, 2), firstSteps({firstRun: "done"}, 0, 0), done(firstSteps({firstRun: "shown", seenGuide: "1"}, 1, 2))]));""")
    out = json.loads(subprocess.run(["node", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert out == [[False, False, False, False], None, None, [True, True, True, False]]
