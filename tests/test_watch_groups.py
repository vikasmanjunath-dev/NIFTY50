"""Watchlist groups (F-027): one group per stock, at most eight, old saved files still load, new ones round-trip."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source


def piece(source, start, end="\n}\n"):
    a = source.index(start)
    return source[a:source.index(end, a) + len(end)]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_moving_and_restoring():
    move = piece((WEB / "common.js").read_text(), "export function moveToGroup").replace("export ", "")
    saved = piece(app_source(), "function readSaved")
    script = move + saved + """
let g = moveToGroup({}, "a", " Banks "); g = moveToGroup(g, "a", "Ideas");
const full = Object.fromEntries([..."12345678"].map((n) => [n, ["x" + n]]));
console.log(JSON.stringify([g, moveToGroup(g, "a", ""), Object.keys(moveToGroup(full, "z", "ninth")).length,
  readSaved('{"watch":["NSE:TCS"]}'), readSaved(JSON.stringify({groups: {IT: ["NSE:TCS", "<b>"], Bad: 5}})).groups]));"""
    out = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert out == [{"Ideas": ["a"]}, {}, 8, {"watch": ["NSE:TCS"], "holdings": []}, {"IT": ["NSE:TCS"]}]


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_settings_travel_with_the_backup_and_bad_ones_are_dropped():
    source = app_source()
    script = piece(source, "function readSaved") + """
const good = {theme: "dark", textSize: "large", alertAt: "0.8", longTerm: "1", view: '{"horizon":"20"}', searches: '[{"name":"a","q":"b"}]', "desk.pins": '["cost"]'};
const bad = {theme: "<x>", alertAt: "9", view: "nonsense", searches: "{}", "desk.pins": "[1]", other: "1"};
console.log(JSON.stringify([readSaved(JSON.stringify({settings: good})).settings, readSaved(JSON.stringify({settings: bad})).settings ?? null, good]));"""
    kept, dropped, good = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True).stdout)
    assert kept == good and dropped is None
    kept_keys = source[source.index("const KEPT"):source.index("]", source.index("const KEPT"))]
    assert all(f'"{k}"' in kept_keys for k in good)
