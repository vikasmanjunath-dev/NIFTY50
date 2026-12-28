"""Faults seen at 375px in Chrome (swarm 8): a Nifty 500 star asked for a page it has not got, and cut-off or squeezed text."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source
from nifty_analyser.ops import thresholds


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_watchlist_asks_for_stock_pages_only_where_there_is_one():
    source = app_source()
    a = source.index("  // Ask for a stock page only where there is one")
    body = source[a:source.index("  const columns =", a)]
    out = subprocess.run(["node", "--input-type=module", "-e", """
async function run(rows) {
  const asked = [], ids = ["NSE:TCS", "NSE:ABB"];
  const get = async (path) => { asked.push(path); if (path === "/api/overview") { if (!rows) throw new Error("down"); return { rows }; } return {}; };
""" + body + """
  return asked.filter((p) => p.startsWith("/api/stock/"));
}
console.log(JSON.stringify([await run([{ id: "NSE:TCS" }]), await run(null), await run([])]));"""], capture_output=True, text=True, check=True)
    both = ["/api/stock/NSE%3ATCS", "/api/stock/NSE%3AABB"]
    assert json.loads(out.stdout) == [both[:1], both, both]


def test_narrow_screen_rules():
