"""Stars outside the Nifty 50 on My summary, shared links and calendar text (F-901..F-903)."""
import json
import shutil
import subprocess

import pytest

from appsource import WEB, app_source

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="node is not installed")

# A page element is [tag, children...]; a route that is not in `routes` fails like a missing one.
STUBS = """
const h = (tag, attrs, ...kids) => ({ tag, attrs, kids: kids.flat(Infinity) });
const card = (...k) => h("card", {}, ...k), header = (t) => [h("h1", {}, t)], notice = () => "", settingsCard = () => "";
const pct = (v) => (v == null ? "-" : `${(v * 100).toFixed(1)}%`), range = () => "range";
const holdings = new Map(), asked = [];
const get = async (path) => { asked.push(path); if (path in routes) return routes[path]; throw new Error("Not found."); };
const text = (n) => (n == null || n === false ? "" : typeof n !== "object" ? String(n) : n.kids.map(text).join("|"));
const all = (n, tag) => (typeof n !== "object" || !n ? [] : [...(n.tag === tag ? [n] : []), ...n.kids.flatMap((k) => all(k, tag))]);
"""


def _node(script: str):
    out = subprocess.run(["node", "--input-type=module", "-e", STUBS + script], capture_output=True, text=True, check=True)
    return json.loads(out.stdout)


def _cut(start: str, end: str) -> str:
    source = app_source()
    a = source.index(start)
    return source[a:source.index(end, a) + len(end)]


def _summary(watch: list, routes: dict) -> dict:
    helpers = _cut("const signed =", "return found.filter(Boolean);\n}\n")
    page = _cut("async function summary()", "\n}\n")
    return _node(f"""const routes = {json.dumps(routes)}, watch = new Set({json.dumps(watch)});
{helpers}{page}
const page = h("main", {{}}, ...(await summary()));
console.log(JSON.stringify({{ text: text(page), tables: all(page, "table").length, print: all(page, "button").length, links: all(page, "a").map((a) => a.attrs.href) }}));""")


OVERVIEW = {"rows": [{"id": "NSE:INFY", "symbol": "INFY"}], "upcoming": [], "data_date": "2026-12-28"}
ROUTES = {"/api/overview": OVERVIEW, "/api/m500/stock/IDEA": {"symbol": "IDEA", "date": "2026-12-28", "latest": {"ret": 0.012}}}


def test_summary_lists_stars_outside_the_nifty_50():
    only = _summary(["NSE:IDEA"], ROUTES)
    assert only["tables"] == 1 and only["print"] == 1 and "Star a stock" not in only["text"]
    assert "Outside the Nifty 50" in only["text"] and "+1.2%" in only["text"] and "#/m500/IDEA" in only["links"]
    assert _summary(["NSE:IDEA", "NSE:INFY"], ROUTES)["tables"] == 2
    none = _summary([], ROUTES)
    assert "Star a stock" in none["text"] and none["print"] == 0 and "Outside" not in none["text"]


def test_summary_counts_a_wider_star_it_cannot_fetch():
    page = _summary(["NSE:IDEA"], {"/api/overview": OVERVIEW})
    assert page["tables"] == 0 and "1 starred stock(s) outside the Nifty 50 have no figures here." in page["text"]


def test_shared_link_keeps_wider_stocks_and_says_what_it_left_out():
    helpers = _cut("const signed =", "return found.filter(Boolean);\n}\n")
    page = _cut("const sharedIds =", "\n") + _cut("function sharedRest(", "\n}\n") + _cut("async function shared(arg)", "\n}\n")
    out = _node(f"""const routes = {json.dumps(ROUTES)}, watch = new Set(); const localStorage = {{ setItem() {{}} }};
{helpers}{page}
const view = h("main", {{}}, ...(await shared("INFY,IDEA,ZZZ,../x")));
all(view, "button")[0].attrs.onclick();
console.log(JSON.stringify({{ text: text(view), links: all(view, "a").map((a) => a.attrs.href), watch: [...watch], asked }}));""")
    assert out["watch"] == ["NSE:INFY", "NSE:IDEA"] and "#/m500/IDEA" in out["links"]
    assert "2 name(s) in this link are not shown" in out["text"] and "+1.2% on 2026-12-28" in out["text"]
    assert out["asked"] == ["/api/overview", "/api/m500/stock/IDEA", "/api/m500/stock/ZZZ"]


def test_calendar_says_which_stars_it_did_not_check():
    source = (WEB / "calendar.js").read_text().replace("export ", "")
    fn = lambda start, end: source[source.index(start):source.index(end, source.index(start)) + len(end)]
    out = _node("const routes = {}, KIND = {};\n" + fn("const outsideNote", "\n};\n") + fn("function comingFor(", "\n}\n") + fn("function comingBlock(", "\n}\n") + """
const rows = [{ id: "NSE:INFY" }];
const block = (stars, covered) => text(h("div", {}, ...comingBlock([], new Set(stars), "2026-12-28", outsideNote(new Set(stars), covered))));
console.log(JSON.stringify([block(["NSE:INFY"], rows), block(["NSE:INFY", "NSE:IDEA"], rows), block(["NSE:IDEA", "NSE:YESBANK"], rows), block(["NSE:IDEA"], undefined)]));""")
    assert "outside it" not in out[0] and "outside it" not in out[3]
    assert "1 of your starred stocks is outside it: not checked." in out[1] and "2 of your starred stocks are outside it" in out[2]
