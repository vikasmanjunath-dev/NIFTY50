"""End-to-end check of the web app against the real local data: every route, then the main pages in a real browser.
Run: python3 scripts/smoke_web.py   (exit code 1 if any page or route is broken). The browser part needs Playwright and
Google Chrome; it starts its own server on a free local port above 8400 and stops it afterwards."""
import contextlib
import socket
import sys
import threading
import time
from pathlib import Path

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from serve import build_context

from nifty_analyser.ops.api import create_app
from nifty_analyser.ops.quant_api import attach_quant
from nifty_analyser.ops.web import attach_web

# The main pages, by the part of the address after "#/".
PAGES = ["today", "markets", "preopen", "meetings", "guide", "record", "review", "calendar", "filings", "ask", "model", "system",
         "portfolio", "compare", "summary", "report", "trades", "limits", "watch", "nosuch", "stock/", "sector/", "sheet"]   # the last four must say "not found"


@contextlib.contextmanager
def serving(app, first_port: int = 8401):
    """Serve the app on the first free local port from `first_port`; only this server is stopped on leaving."""
    import uvicorn

    sock = socket.socket()
    for port in range(first_port, first_port + 100):
        try:
            sock.bind(("127.0.0.1", port))
            break
        except OSError:
            continue
    else:
        raise OSError("no free port")
    server = uvicorn.Server(uvicorn.Config(app, log_level="critical"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True)
    thread.start()
    try:
        while not server.started:
            if not thread.is_alive():
                raise OSError("the server did not start")
            time.sleep(0.05)
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        sock.close()


def check_pages(browser, base: str, pages: list[str], script: str | None = None, wait_ms: int = 45_000) -> list[str]:
    """Open each page and report script errors, failed requests for the app's own files and pages that did not draw.
    `script` replaces app.js, so that a test can plant an error. Nothing is written: every POST is answered here."""
    context = browser.new_context(service_workers="block")
    problems: list[str] = []

    def handle(route):
        if route.request.method != "GET":
            return route.fulfill(json={})
        if script is not None and route.request.url.endswith("/static/app.js"):
            return route.fulfill(content_type="text/javascript", body=script)
        return route.continue_()

    context.route("**/*", handle)
    try:
        for name in pages:
            tab = context.new_page()
            tab.on("pageerror", lambda e, name=name: problems.append(f"{name}: script error: {e}"))
            tab.on("response", lambda r, name=name: (r.status >= 500 or (r.status >= 400 and "/static/" in r.url))
                   and problems.append(f"{name}: {r.status} {r.url}"))
            try:
                tab.goto(f"{base}/#/{name}")
                tab.wait_for_selector("#view h1", timeout=wait_ms)      # the default is long: a busy computer can take long to start
                tab.wait_for_load_state("networkidle")
                heading = tab.inner_text("#view h1")
                if heading == "Page not available":
                    problems.append(f"{name}: {tab.inner_text('#view')[:200]}")
            except Exception as e:  # noqa: BLE001  a page that never draws is the finding, not a crash of the check
                problems.append(f"{name}: did not draw ({type(e).__name__})")
            tab.close()
    finally:
        context.close()
    return problems


def browser_pages(data: dict) -> list[str]:
    """The fixed pages plus one stock, one sector and one of the 500, taken from the overview."""
    rows = data.get("rows") or []
    if not rows:
        return PAGES
    return PAGES + [f"stock/{rows[0]['id']}", f"sector/{rows[0]['sector']}", f"m500/{rows[0]['symbol']}"]


def main():
    ctx, psi, metrics = build_context()
    client = TestClient(attach_web(attach_quant(create_app(ctx, psi, metrics), ctx=ctx), ctx), base_url="http://127.0.0.1")
    overview = client.get("/api/overview").json()
    ids = [r["id"] for r in overview["rows"]]
    paths = ["/", "/sw.js", "/static/app.js", "/static/app.css", "/api/model", "/api/system", "/api/backup", "/api/filings", "/api/filings/categories", "/v3/health"]
    paths += [f"/api/stock/{i}" for i in ids] + ["/static/quant.js", "/api/quant/measures", "/api/calendar", "/api/review", "/static/calendar.js"] + [f"/api/quant/stock/{i}" for i in ids]
    if ids:
        sent = client.post("/api/portfolio", json={"holdings": ",".join(f"{i}:1000" for i in ids[:5])}, headers={"X-Requested-With": "nifty-web"})
    bad = [(p, r.status_code) for p in paths if (r := client.get(p)).status_code != 200]
    if ids and sent.status_code != 200:
        bad.append(("POST /api/portfolio", sent.status_code))
    print(f"forecast status {overview['status']}, {len(ids)} stocks, {len(paths)} routes checked, {len(bad)} failed")
    for path, code in bad[:10]:
        print("  ", code, path)
    broken = []
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw, serving(client.app) as base:
            browser = pw.chromium.launch(channel="chrome")
            pages = browser_pages(overview)
            broken = check_pages(browser, base, pages)
            browser.close()
        print(f"{len(pages)} pages opened in Chrome, {len(broken)} problem(s)")
        for line in broken[:20]:
            print("  ", line)
    except ImportError:
        print("browser check skipped: Playwright is not installed")
    sys.exit(1 if bad or broken else 0)


if __name__ == "__main__":
    from nifty_analyser.cli import help_only
    help_only(__doc__)
    main()
