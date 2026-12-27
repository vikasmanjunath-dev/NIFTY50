"""Bare symbol links open the stock; unknown page names say so (F-026)."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_bare_symbol_becomes_an_id():
    source = (WEB / "app.js").read_text()
    line = next(x for x in source.splitlines() if x.startswith("const fullId"))
    out = subprocess.run(["node", "-e", line + 'console.log(JSON.stringify(["TCS","m&m","NSE:TCS",undefined].map(fullId)))'],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["NSE:TCS", "NSE:M&M", "NSE:TCS", None]
    assert "Object.hasOwn(routes, name) ? routes[name] : notFound" in source
