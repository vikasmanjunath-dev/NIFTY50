"""Open desk cards in Chrome against a running app and report errors and sideways scroll at 1280 and 375 px.
    python3 scripts/desk_shot.py http://127.0.0.1:8317 impact flags ..."""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base, keys = sys.argv[1], sys.argv[2:]
shots = Path(sys.argv[0]).resolve().parent.parent / "data" / "desk_shots"
shots.mkdir(parents=True, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    for width in (1280, 375):
        page = b.new_page(viewport={"width": width, "height": 800}, service_workers="block")
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.on("pageerror", lambda e: errors.append(str(e)))
        for key in keys:
            path, _, query = key.partition("?")
            page.goto(f"{base}/#/desk/{key}" if path != "index" else f"{base}/#/desk")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(500)          # a hash change starts its requests a moment later
            page.locator("#view").get_by_text("Loading…").wait_for(state="detached")
            page.wait_for_timeout(200)
            text = page.inner_text("#view")
            over = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            page.screenshot(path=shots / f"{path}-{width}.png", full_page=False)
            print(width, key, len(text), "overflow" if over > 0 else "ok", "" if "Loading" not in text else "STILL LOADING",
                  text.split("\n")[3:9] if width == 1280 else "")
        print(width, "errors", errors[:5])
        page.close()
    b.close()
