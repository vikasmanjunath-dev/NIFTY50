"""Saved filing searches (F-017): damaged storage is ignored, at most ten are kept, new filings are counted against what was seen."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_stored_searches_and_new_counts(tmp_path):
    source = (WEB / "filings.js").read_text()

    def piece(name):
        start = source.index(f"export function {name}")
        return source[start:source.index("\n}\n", start) + 3]
    key = source[source.index("const filingKey"):source.index("\n", source.index("const filingKey")) + 1]
    good = {"name": "a", "q": "x", "category": "", "seen": {"since": "2026-01-01", "keys": []}}
    (tmp_path / "run.mjs").write_text(f"const MAX_SAVED = 10;\n{key}{piece('newSince')}{piece('readSearches')}" + f"""
const old = [{{symbol: "A", date: "2026-01-01", text: "t"}}], seen = newSince(old, null).seen;
console.log(JSON.stringify([readSearches("not json"), readSearches(null), readSearches(JSON.stringify([1, {{}}, ...Array(12).fill({json.dumps(good)})])).length,
  newSince(old, seen).fresh.length, newSince([{{symbol: "B", date: "2026-01-02", text: "u"}}, ...old], seen).fresh.length]));""")
    out = json.loads(subprocess.run(["node", "run.mjs"], cwd=tmp_path, capture_output=True, text=True, check=True).stdout)
    assert out == [[], [], 10, 0, 1]
