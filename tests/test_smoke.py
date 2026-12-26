"""T-337: the main pages in a real browser. A script error must fail the check (R-42).
Needs Playwright and Google Chrome; skipped where they are absent."""
import pytest

from nifty_analyser.config import DATA_PROCESSED_DIR
from scripts.smoke_web import browser_pages, check_pages, serving
from tests.test_web import site  # noqa: F401  (fixture: a small app on made-up data)
from nifty_analyser.ops.web import WEB_DIR

sync_api = pytest.importorskip("playwright.sync_api")


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as pw:
        try:
            chrome = pw.chromium.launch(channel="chrome")
        except sync_api.Error:
            pytest.skip("Google Chrome is not installed")
        yield chrome
        chrome.close()


@pytest.mark.skipif(not (DATA_PROCESSED_DIR / "models" / "LATEST").exists(), reason="needs the local data")
def test_main_pages_load_on_the_local_data(browser):
    from fastapi.testclient import TestClient

    from nifty_analyser.ops.api import create_app
    from nifty_analyser.ops.quant_api import attach_quant
    from nifty_analyser.ops.web import attach_web
    from scripts.serve import build_context

    ctx, psi, metrics = build_context()
    app = attach_web(attach_quant(create_app(ctx, psi, metrics), ctx=ctx), ctx)
    overview = TestClient(app, base_url="http://127.0.0.1").get("/api/overview").json()
    with serving(app) as base:
        assert check_pages(browser, base, browser_pages(overview)) == []


@pytest.mark.parametrize("planted", ['\nthrow new Error("planted");\n',                      # while loading
                                     '\nsetTimeout(() => { planted.missing(); }, 0);\n',     # after the page has drawn
                                     None])                                                   # inside a page function
def test_planted_script_error_fails(browser, site, planted):  # noqa: F811
    source = (WEB_DIR / "app.js").read_text()
    if planted is None:
        script = source.replace("async function today() {", "async function today() {\n  planted.missing();", 1)
    else:
        script = source + planted
    assert script != source
    with serving(site[1].app) as base:
        assert check_pages(browser, base, ["today"]) == []
        assert check_pages(browser, base, ["today"], script=source) == []      # replacing the file is not itself an error
        problems = check_pages(browser, base, ["today"], script=script, wait_ms=10_000)
        assert any("planted" in p for p in problems), problems
