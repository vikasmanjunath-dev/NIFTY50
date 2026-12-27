"""Filters kept in the address (F-019) survive the router's decoding, drop junk, and the sector list refills (B-300)."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_round_trip_through_the_address(tmp_path):
    (tmp_path / "ui.js").write_text((WEB / "ui.js").read_text())
    (tmp_path / "package.json").write_text('{"type":"module"}')
    (tmp_path / "run.js").write_text("""let url; globalThis.history = { replaceState: (a, b, u) => { url = u; } };
const { readView, writeView } = await import("./ui.js");
writeView("markets", { sector: "Oil, Gas & Fuels/x", sort: "ret", page: 0, segment: "" });
const [, name, arg] = url.split("/");
console.log(JSON.stringify([name, readView(decodeURIComponent(arg), ["sector", "sort", "page"]), readView("%%%&sort=" + "a".repeat(99), ["sort"])]));""")
    out = json.loads(subprocess.run(["node", "run.js"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert out == ["markets", {"sector": "Oil, Gas & Fuels/x", "sort": "ret"}, {}]
    assert "screener.sectors" not in (WEB / "market500.js").read_text()
