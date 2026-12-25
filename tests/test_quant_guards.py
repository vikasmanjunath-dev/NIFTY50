"""Guards on the new pages (T-237): no advice words, nothing private or local-only in the public copy, keyboard reach, speed."""
import importlib.util
import re
import time
from pathlib import Path

from nifty_analyser.features.quant.mix_view import mix_risk
from nifty_analyser.ops.quant_api import screen_table
from nifty_analyser.ops.wording import banned, js_strings
from appsource import app_source

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "nifty_analyser/web"
spec = importlib.util.spec_from_file_location("export_static", ROOT / "scripts" / "export_static.py")
export = importlib.util.module_from_spec(spec)
spec.loader.exec_module(export)
NEW_PAGES = ("quant.js", "explain.js", "review.js")


def test_no_advice_words_and_a_planted_one_is_caught():
    for name in NEW_PAGES:
        text = js_strings((WEB / name).read_text()).replace("Not a ranking of what to buy or sell.", "").replace('"target"', "")
        assert banned(text) == [], name
    assert banned(js_strings('const x = "you should buy this";')) == ["buy"]


def test_private_files_are_refused_in_the_public_copy(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "overview.json").write_text("{}")
    assert export.private_files(tmp_path) == []
    for name in ("data/quant.json", "data/usage.json", "data/vol_ledger.jsonl", "quant_ledger.jsonl"):
        (tmp_path / name).write_text("{}")
    assert len(export.private_files(tmp_path)) == 4


def test_the_public_copy_drops_what_only_works_locally():
    app = app_source()
    for old, new in export.APP_EDITS:
        assert old in app, old[:60]
        app = app.replace(old, new)
    assert '"#/review"' not in app.split("const routes")[0]
    page = (WEB / "portfolio.js").read_text()
    for old, new in export.PORTFOLIO_EDITS:
        assert old in page, old
        page = page.replace(old, new)
    assert "importer.append(" not in page
    assert export.public_stock({"overnight_gaps": [0.1], "symbol": "X"}) == {"overnight_gaps": None, "symbol": "X", "next_range": None, "time_of_day": None}


def test_controls_are_reachable_by_keyboard():
    for name in NEW_PAGES:
        source = (WEB / name).read_text()
        assert not re.search(r'h\("(div|span|td|th|p)",\s*\{[^}]*onclick', source), name


def test_the_table_and_the_mix_are_fast():
    ids = [f"S{i}" for i in range(50)]
    values = {"as_of": "2026-12-24", "stocks": {i: {} for i in ids},
              "mix": {"names": ids, "correlation": [[1.0 if a == b else 0.3 for b in ids] for a in ids], "level_multiplier": 1.2, "horizon_days": 5, "loss_k": 1.561}}
    vols = {"forecasts": {i: {"forecast_vol_annualised": 0.2} for i in ids}}
    start = time.perf_counter()
    screen_table(values)
    mix_risk({i: 1000.0 for i in ids}, values, vols)
    assert time.perf_counter() - start < 1.0
