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
    css = (WEB / "app.css").read_text()
    assert ".report th,.report td{white-space:normal}" in css       # "in tests ..." was cut off in the monthly report
    assert ".report td.date{white-space:nowrap}" in css and all('{ class: "date" }' in (WEB / n).read_text() for n in ("stock.js", "portfolio.js"))   # nor broken mid-date
    assert ".facts{align-items:center}" in css                      # a glossary button sat below its own value
    assert ".links strong{flex:none" in css and ".links button{flex:none;white-space:nowrap}" in css
    assert 'h("p", { class: "noprint" }, h("button"' in app_source()  # the sheet's print button covered its back link


def test_limits_wrap_and_larger_text_keeps_figures_in_the_row():
    css = (WEB / "app.css").read_text()
    assert ".list>.filing.holding.limit{flex-wrap:wrap}" in css and ":root[data-text] :not(.names)>.row{grid-template-columns:minmax(max-content" in css
    assert 'class: "filing holding limit"' in (WEB / "local.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")
def test_losses_steps_and_stamps_read_as_meant():
    """A trade-book loss showed as "₹-7,775"; a late refresh repeated "skipped after deadline:" 25 times; 11/12 read as November."""
    money = next(line for line in (WEB / "portfolio.js").read_text().splitlines() if line.startswith("export const rupees")).replace("export ", "")
    system = (WEB / "system.js").read_text()
    stamp = next(line for line in system.splitlines() if line.startswith("const localStamp"))
    a = system.index("function stepNames(")
    out = subprocess.run(["node", "-e", "\n".join([money, stamp, system[a:system.index("\n}\n", a) + 3]]) + """
console.log(JSON.stringify([rupees(-7775), rupees(-0.2), rupees(100000), localStamp("2026-12-11T09:33:00"),
  stepNames(["macro", "skipped after deadline: a", "skipped after deadline: b", "skipped after deadline: a"])]));"""],
        capture_output=True, text=True, check=True, env={"TZ": "Asia/Kolkata", "PATH": "/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin"})
    assert json.loads(out.stdout) == ["−₹7,775", "₹0", "₹1,00,000", "2026-12-11 15:03", "macro, skipped after deadline: a, b"]


def test_wording_for_more_than_two_charts_and_for_one_holding():
    assert '"each starts"' in app_source()
    assert 'read.length === 1 ? "this one"' in (WEB / "local.js").read_text()


def test_the_same_limit_is_kept_once(tmp_path):
    rule = {"id": "NSE:TCS", "measure": "vol_20d", "above": 0.3}
    other = {**rule, "above": 0.4}
    assert thresholds.save([rule, other, {**rule, "id": "nse:tcs "}], tmp_path) == [rule, other]


def test_today_notices_do_not_overlap_and_the_summary_wraps_the_filing():
    css = (WEB / "app.css").read_text()
    assert "a.notice{display:block}" in css and "table.wraps th,td.wrap{white-space:normal}" in css and '{ class: "wrap" }' in app_source()
