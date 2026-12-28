"""Writes a static, read-only snapshot of the web app to dist/nifty-tremor/ for static hosting (Vercel).
Deploy: python3 scripts/export_static.py && vercel deploy dist/nifty-tremor --prod --yes"""
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import numpy as np
import pandas as pd
from fastapi import FastAPI
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

from serve import build_context  # noqa: E402

from nifty_analyser.config import DATA_PROCESSED_DIR  # noqa: E402
from nifty_analyser.data.ingest import load_cached  # noqa: E402
from nifty_analyser.data.instrument_master import get_instrument  # noqa: E402
from nifty_analyser.eval.promises import rate  # noqa: E402
from nifty_analyser.ops.wipe import PERSONAL
from nifty_analyser.ops.audit import AuditLog  # noqa: E402
from nifty_analyser.ops.web import PAGES, PAGES_WITH_ARGUMENT, WEB_DIR, WebData, attach_web  # noqa: E402

OUT = ROOT / "dist" / "nifty-tremor"
NAME = "Nifty Tremor"


def ledger_anchor(processed) -> dict:
    """Last sequence number and hash of each forward ledger. Published copies date these outside this computer, so a
    later rewrite of a ledger would no longer match. Hashes reveal nothing about the contents."""
    out = {}
    for path in sorted(Path(processed).glob("*ledger*.jsonl")):
        if path.name in PERSONAL:       # the entry number alone would publish how often the owner decided or traded
            continue
        log = AuditLog(path)
        entries = log.read()
        if entries:
            out[path.stem] = {"seq": entries[-1]["seq"], "hash": entries[-1]["hash"], "chain_ok": log.verify()[0]}
    return out


LOCAL_ONLY_FILES = ("size.js", "intraday.js", "local.js", "desk.js", "deskindex.js", "desklinks.js", "table.js", "today_desk.js")  # position sizing is not published (risk R-09); neither is the intraday page (D-010, R-18), nor the trade book and limits screens


def copy_web(target: Path) -> None:
    shutil.copytree(WEB_DIR, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*LOCAL_ONLY_FILES))
    for name in LOCAL_ONLY_FILES:
        (target / name).unlink(missing_ok=True)  # left behind by an earlier export


def public_stock(stock: dict) -> dict:
    """Next-day ranges stay on the owner's computer: publishing them was not decided (risk R-09)."""
    out = {**stock, "next_range": None, "time_of_day": None}
    if "overnight_gaps" in out:
        out["overnight_gaps"] = None      # only the position-size tool reads them, and it is not published
    if out.get("promises"):     # the same claims as the hosted Model page: none about loss or mix figures
        out["promises"] = public_model({"promises": out["promises"]})["promises"]
    return out


APP_FILES = ("app.js", "common.js", "stock.js", "lists.js", "filings.js", "model.js", "system.js")

# Text in the app scripts (APP_FILES) that only makes sense for the local app: (as written, as published).
APP_EDITS = [
    ("Question answering is off. Restart the server with: python3 scripts/serve.py --evidence --explain (needs Ollama).",
     "Question answering is not available on the hosted snapshot; it needs the local app."),
    ("Run scripts/daily_refresh.py.", "This hosted snapshot has not been updated."),
    ("by a model running on this computer", "by a model in the local app"),
    ("No forecasts yet. Run scripts/forecast_volatility.py.", "This hosted snapshot has no forecasts yet."),
    ("The app's server on this computer is not running. Double-click Nifty Analyser.command in the project folder; this page reloads by itself once it is up.", "The site cannot be reached. Check your connection and try again."),
    # the pre-open list is never published, so do not link to it
    ('h("a", { href: "#/preopen" }, "Before the open"), ', ""),
    ('h("a", { href: "#/system" }, "Refresh on the System page")', '"This hosted copy updates once a day."'),
    # the 500-stock pages need the local data and are never published (D-010)
    ('h("a", { href: "#/markets" }, "Nifty 500"), ', ""),
    # the weekly review and the holdings file need this computer's server
    ('h("a", { href: "#/review" }, "Past week"), ', ""),
    ('h("a", { href: "#/calendar" }, "Calendar"), ', ""),
    ('h("h2", {}, "Records"), checkCard(), ', ""),       # there is no server to check them with
    ('h("h2", {}, "Your data"), wipeCard(), h("p", {}, h("a", { href: "#/trades" }, "Trade book"), " · ", h("a", { href: "#/limits" }, "Your limits"), " · ", h("a", { href: "#/journal" }, "Decision journal")),', ""),       # there is no server, so no journal to remove
    ("Could not start the refresh.", "This is a hosted snapshot; refresh runs only in the local app."),
    ('h("p", {}, h("a", { href: "/api/backup", download: "" }, "Download a backup of these records"))', '""'),
]


# the holdings file is read by this computer's server
PORTFOLIO_EDITS = [("importer.append(", "[].push(")]


def private_files(out: Path) -> list[str]:
    """Files that must never be in the public copy: ledgers, holdings-related values and the usage count."""
    return sorted(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()
                  and (p.name in ("quant.json", "quant500.json", "usage.json", "price_check50.json", "kept_promises.json") or p.suffix == ".jsonl"))


def public_system(system: dict) -> dict:
    """The hosted copy is public: leave out what the owner did and when."""
    kept = {k: v for k, v in system.items() if k != "budget"}     # step times show the same
    return {**kept, "public": True, "recent": [], "audit_entries": 0, "runs": []}  # run times show when the owner uses the Mac


# Pages that need this computer's data or server: the hosted copy has nothing to show at their addresses.
LOCAL_PAGES = ("markets", "m500", "review", "calendar", "trades", "limits", "journal", "history500", "week500")


def page_redirects() -> list[dict]:
    """A typed or shared path such as /system opens that page instead of the host's 404 (B-49)."""
    plain, with_argument = ("|".join(p for p in pages if p not in LOCAL_PAGES) for pages in (PAGES, PAGES_WITH_ARGUMENT))
    return [{"source": f"/:page({plain})", "destination": "/#/:page", "permanent": False},
            {"source": f"/:page({with_argument})/:arg", "destination": "/#/:page/:arg", "permanent": False}]


SITE = "https://nifty-tremor.vercel.app"
HEAD_TAGS = (f'<link rel="canonical" href="{SITE}/">\n<meta property="og:url" content="{SITE}/">\n'
             '<meta property="og:type" content="website">\n<meta name="twitter:card" content="summary">\n')


PUBLIC_CLAIMS = ("90% range", "probability level")      # about figures the hosted copy shows; loss and mix figures it does not


def public_model(model: dict) -> dict:
    promises = model.get("promises")
    if not promises:
        return model
    claims = [c for c in promises.get("claims", []) if c["claim"].endswith(PUBLIC_CLAIMS)]
    return {**model, "promises": {**promises, "claims": claims, "kept_rate": rate(claims)}}


RECENT_PER_COMPANY = 10


def public_extras(out: Path) -> None:
    """Pages only a public site needs: a plain 404 and a robots file."""
    (out / "404.html").write_text(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        f'<title>Page not found · {NAME}</title><style>:root{{color-scheme:light dark}}'
        'body{font:17px/1.5 -apple-system,system-ui,sans-serif;margin:20vh auto;max-width:32ch;padding:0 20px}</style>'
        '<h1>Page not found</h1><p>Nothing is published at this address.</p><p><a href="/">Go to Today</a></p></html>')
    (out / "robots.txt").write_text("User-agent: *\nAllow: /\n")


def main():
    ctx = build_context()
    ctx = ctx[0] if isinstance(ctx, tuple) else ctx
    data = WebData(ctx)
    client = TestClient(attach_web(FastAPI(), ctx, data, hosts=["testserver"]))
    (OUT / "data").mkdir(parents=True, exist_ok=True)
    copy_web(OUT / "static")

    def save(name, value):
        (OUT / "data" / f"{name}.json").write_text(json.dumps(value, separators=(",", ":"), allow_nan=False))

    def get(path):
        response = client.get(path)
        response.raise_for_status()
        return response.json()

    overview = get("/api/overview")
    if overview["status"] != "OK":
        sys.exit(f"forecast status is {overview['status']}; run scripts/daily_refresh.py first")
    save("overview", overview)
    save("model", public_model(get("/api/model")))
    save("record", get("/api/record"))
    save("preopen", {"status": "LOCAL_ONLY"})   # risk R-09: not published
    save("anchor", ledger_anchor(DATA_PROCESSED_DIR))
    save("system", {**public_system(get("/api/system")), "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds")})
    save("refresh", {"running": False, "ok": None, "message": ""})
    save("filings_categories", get("/api/filings/categories"))
    ids = [r["id"] for r in overview["rows"]]
    for iid in ids:
        save(f"stock_{iid.replace(':', '_')}", public_stock(get(f"/api/stock/{quote(iid)}")))
    for sector in {r["sector"] for r in overview["rows"] if r["sector"]}:
        save(f"sector_{sector.replace('/', '_').replace(' ', '-')}", get(f"/api/sector/{quote(sector)}"))
    # newest 100 filings per company, so company filters keep working
    filings = [f for iid in ids for f in data.filings(instrument=iid, limit=100)]
    save("filings", sorted(filings, key=lambda f: f["date"], reverse=True))
    # Today only asks for the few newest of the watched companies: a small file spares that visit the large one.
    recent = [f for iid in ids for f in data.filings(instrument=iid, limit=RECENT_PER_COMPANY)]
    save("filings_recent", sorted(recent, key=lambda f: f["date"], reverse=True))

    returns = {}
    for iid in ids:
        bars = load_cached(iid)
        returns[iid] = np.log(bars[bars.quality_flag != "FAIL"].set_index("event_time").close).diff().tail(250)
    test = ROOT / "reports" / "portfolio_backtest.json"
    save("portfolio", {"blocks": data.forecasts()[1], "corr": pd.DataFrame(returns).corr().fillna(0.0).round(6).to_dict(),
                       "symbols": {i: get_instrument(i).symbol for i in ids}, "test": json.loads(test.read_text()) if test.exists() else {}})

    def edit(path, old, new):
        text = path.read_text()
        if old not in text:
            sys.exit(f"{path.name}: expected text not found: {old}")
        path.write_text(text.replace(old, new))

    page = OUT / "index.html"
    shutil.copy(WEB_DIR / "index.html", page)
    edit(page, '<script src="/static/app.js"', '<script src="/static/shim.js"></script>\n<script src="/static/app.js"')
    edit(page, "<title>", HEAD_TAGS + "<title>")
    edit(page, '  <a href="#/desk" class="wide"><svg aria-hidden="true" focusable="false"><use href="#i-desk"/></svg><span>Intraday desk</span></a>\n', "")                          # the desk is local only
    public_extras(OUT)
    shutil.copy(ROOT / "scripts" / "static_shim.js", OUT / "static" / "shim.js")
    shutil.copy(WEB_DIR / "sw.js", OUT / "sw.js")
    scripts = [OUT / "static" / name for name in APP_FILES]
    for old, new in APP_EDITS:
        holders = [p for p in scripts if old in p.read_text()]
        if not holders:
            sys.exit(f"app scripts: expected text not found: {old}")
        for path in holders:
            edit(path, old, new)
    for old, new in PORTFOLIO_EDITS:
        edit(OUT / "static" / "portfolio.js", old, new)
    # without the shim an offline visit would call the live API, which is not there
    edit(OUT / "sw.js", '"/static/app.js", ', '"/static/app.js", "/static/shim.js", ')
    for worker in (OUT / "sw.js", OUT / "static" / "sw.js"):
        edit(worker, '"/static/intraday.js", "/static/local.js", "/static/desk.js", "/static/deskindex.js", "/static/desklinks.js", "/static/table.js", "/static/today_desk.js", ', "")           # a cached file that is not there would fail the whole offline install
    for path in (page, *scripts, OUT / "static" / "manifest.webmanifest"):
        path.write_text(path.read_text().replace("Nifty Analyser", NAME))
    if found := private_files(OUT):
        sys.exit(f"private files in the public copy, not publishing: {found}")
    headers = {"Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                                          "frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
               "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Cache-Control": "no-cache"}
    (OUT / "vercel.json").write_text(json.dumps({"redirects": page_redirects(), "headers": [{"source": "/(.*)", "headers": [{"key": k, "value": v} for k, v in headers.items()]}]}))
    print(f"{OUT}: {len(ids)} stocks, data to {overview['data_date']}")


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
