"""Today's latest filings follow holdings as well as stars (F-601)."""
from pathlib import Path

APP = (Path(__file__).resolve().parents[1] / "nifty_analyser" / "web" / "app.js").read_text()


def test_latest_filings_use_watched_and_held_names():
    block = APP[APP.index("const news = h("):APP.index("if (data.stale)")]
    assert "names = new Set([...watch, ...holdings.keys()])" in block
    assert 'instrument=${encodeURIComponent([...names].join(","))}' in block and "[...watch].join" not in block
    assert "watchlist and holdings" in block
