"""Offline page (F-025): names the last data date this device saw, never old figures; damaged storage says nothing."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_only_dates_are_recalled(tmp_path):
    source = (WEB / "common.js").read_text()
    start = source.index("export const lastDataLine")
    fn = source[start:source.index("\n};\n", start) + 4]
    (tmp_path / "run.mjs").write_text(fn + """console.log(JSON.stringify([lastDataLine('{"to":"2026-12-24","on":"2026-12-27"}'), lastDataLine(null), lastDataLine('{"to":"<b>","on":1}'), lastDataLine("x")]));""")
    out = json.loads(subprocess.run(["node", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert "data to 2026-12-24, seen on 2026-12-27" in out[0] and out[1:] == ["", "", ""]
    assert "/api/" not in (WEB / "sw.js").read_text().split("const SHELL")[1].split(";")[0]
