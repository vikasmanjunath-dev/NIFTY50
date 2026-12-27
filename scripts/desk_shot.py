"""Open desk cards in Chrome against a running app and report errors and sideways scroll at 1280 and 375 px.
    python3 scripts/desk_shot.py http://127.0.0.1:8317 impact flags ..."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main(base: str, keys: list[str]) -> None:
    from playwright.sync_api import sync_playwright

    shots = Path(__file__).resolve().parents[1] / "data" / "desk_shots"
    shots.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel="chrome")
        for width in (1280, 375):
            page = browser.new_page(viewport={"width": width, "height": 800}, service_workers="block")
            errors: list[str] = []
            page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: errors.append(str(e)))
            for key in keys:
                path = key.partition("?")[0]
                page.goto(f"{base}/#/desk/{key}" if path != "index" else f"{base}/#/desk")
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(500)          # a hash change starts its requests a moment later
                page.locator("#view").get_by_text("Loading…").wait_for(state="detached")
                over = page.evaluate("document.documentElement.scrollWidth - innerWidth")
                page.screenshot(path=shots / f"{path}-{width}.png")
                print(width, key, len(page.inner_text("#view")), "overflow" if over > 0 else "ok")
            print(width, "errors", errors[:5])
            page.close()
        browser.close()


if __name__ == "__main__":
    from nifty_analyser.cli import help_only

    if len(sys.argv) < 3:
        help_only(__doc__)
        sys.exit("give the app's address and at least one card")
    main(sys.argv[1], sys.argv[2:])
