"""Report a wrong figure (F-035): a text block on the clipboard; nothing is sent."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_block_names_page_date_and_figure():
    source = (WEB / "ui.js").read_text()
    part = source[source.index("export const reportText"):source.index("export function reportButton")].replace("export ", "")
    out = subprocess.run(["node", "-e", part + 'console.log(JSON.stringify(reportText({address:"#/stock/NSE:TCS",title:"TCS",asOf:"IT",value:"41%"})))'],
                         capture_output=True, text=True, check=True).stdout
    assert json.loads(out).splitlines()[:5] == ["Wrong figure", "Page: #/stock/NSE:TCS", "Title: TCS", "As of: IT", "Figure: 41%"]
    button = source[source.index("export function reportButton"):]
    assert "fetch(" not in button and "nothing was sent" in button
