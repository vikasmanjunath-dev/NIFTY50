"""The Model page gets the scoreboard, a missing file is fine, and "not yet" is never worded as a pass (T-257)."""
import json
from pathlib import Path
from types import SimpleNamespace

from nifty_analyser.ops.web import WebData

ROOT = Path(__file__).resolve().parents[1]


def page(tmp_path):
    data = WebData(SimpleNamespace(), processed=tmp_path, raw=tmp_path, reports=tmp_path)
    data.reliability = lambda: {}
    return data.model()


def test_the_scoreboard_reaches_the_page(tmp_path):
    assert page(tmp_path)["promises"] is None
    (tmp_path / "kept_promises.json").write_text(json.dumps({"as_of": "2030-01-01", "claims": []}))
    assert page(tmp_path)["promises"]["as_of"] == "2030-01-01"


def test_wording_and_the_daily_run():
    source = (ROOT / "nifty_analyser/web/quant.js").read_text()
    assert 'not_yet: ["Too early to say"' in source and "promiseSection(d.promises)" in (ROOT / "nifty_analyser/web/app.js").read_text()
    assert '"kept_promises.py"' in (ROOT / "scripts/daily_refresh.py").read_text()
    assert 'DATA_PROCESSED_DIR / "kept_promises.json"' in (ROOT / "scripts/kept_promises.py").read_text()
