"""Chart as table (F-015): opening "Show figures" lists every point with the same formatter as the chart."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB

STUB = """
class El { constructor(t) { this.tag = t; this.kids = []; this.on = {}; this.attrs = {}; }
  setAttribute(k, v) { this.attrs[k] = v; } addEventListener(k, f) { this.on[k] = f; }
  append(...c) { this.kids.push(...c); } get firstChild() { return this.kids[0]; } }
globalThis.innerWidth = 375;
globalThis.document = { createElement: (t) => new El(t), createElementNS: (_, t) => new El(t) };
const text = (e) => (typeof e === "string" ? e : e.kids.map(text).join(" "));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_figures_match_the_series(tmp_path):
    (tmp_path / "ui.js").write_text((WEB / "ui.js").read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "run.js").write_text(STUB + """const { chart } = await import("./ui.js");
const details = chart([{ name: "a", values: [1, 2] }, { name: "b", values: [3, 4] }], ["d1", "d2"], (v) => `r${v}`).kids[2];
const table = details.kids[1], before = table.kids.length;
details.open = true; details.on.toggle(); details.on.toggle();
console.log(JSON.stringify([before, table.kids.length, text(table)]));""")
    before, built, text = json.loads(subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert (before, built) == (0, 1) and text.split() == ["When", "a", "b", "d1", "r1", "r3", "d2", "r2", "r4"]
