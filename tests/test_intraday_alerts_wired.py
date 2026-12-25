"""T-317: the desktop-alert module was removed (the watchlist lives in the browser, so no job can read it). Nothing may still refer to it."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME = "intraday_" + "alerts"


def test_the_module_is_gone():
    assert not (ROOT / "nifty_analyser" / "ops" / f"{NAME}.py").exists()


def test_no_code_or_job_refers_to_it():
    found = [str(f.relative_to(ROOT)) for folder in ("nifty_analyser", "scripts", "tests") for f in sorted((ROOT / folder).rglob("*"))
             if f.suffix in (".py", ".js", ".html", ".sh", ".plist") and f.resolve() != Path(__file__).resolve() and NAME in f.read_text(errors="replace")]
    assert not found, found
