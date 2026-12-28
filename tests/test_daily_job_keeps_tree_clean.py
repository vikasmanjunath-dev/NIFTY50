"""B-314: daily_publish.sh refuses to publish if the refresh changed a tracked file, so daily steps write under data/ only."""
import inspect
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts" / "study")]

import check_intraday_storage
import report_forward500
from nifty_analyser.config import DATA_PROCESSED_DIR


def test_storage_report_is_written_under_data():
    assert inspect.signature(check_intraday_storage.main).parameters["out"].default.parent == DATA_PROCESSED_DIR


def test_the_daily_forward500_step_writes_under_data(monkeypatch):
    got = []
    monkeypatch.setattr(report_forward500, "main", lambda out=None: got.append(out) or 0)
    monkeypatch.setattr(sys, "argv", ["refresh_forward500.py"])
    try:
        runpy.run_path(str(ROOT / "scripts" / "refresh_forward500.py"), run_name="__main__")
    except SystemExit:
        pass
    assert got == [DATA_PROCESSED_DIR / "forward500.md"]
