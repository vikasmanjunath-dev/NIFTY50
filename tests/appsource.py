"""The app's scripts as one text (without `export`, so node can run pieces of it), for tests that look for something on a page."""
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "nifty_analyser" / "web"
APP_FILES = ("app.js", "common.js", "stock.js", "lists.js", "filings.js", "model.js", "system.js")


def app_source() -> str:
    return "\n".join((WEB / name).read_text() for name in APP_FILES).replace("\nexport ", "\n")
