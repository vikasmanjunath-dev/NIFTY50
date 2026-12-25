"""Findings from reading the code added after 1fbb103 (T-339)."""
import importlib.util
import json
from pathlib import Path

from nifty_analyser.ops import decision_journal as journal
from nifty_analyser.ops.audit import AuditLog

ROOT = Path(__file__).resolve().parents[1]


def test_public_anchor_says_nothing_about_the_journal_or_trades(tmp_path):
    spec = importlib.util.spec_from_file_location("export_static", ROOT / "scripts" / "export_static.py")
    export = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(export)
    for name in ("vol_ledger", "journal_ledger", "trades_ledger"):
        AuditLog(tmp_path / f"{name}.jsonl").append("x", {})
    assert list(export.ledger_anchor(tmp_path)) == ["vol_ledger"]


def test_journal_date_is_the_indian_date(tmp_path):
    path = tmp_path / "journal_ledger.jsonl"
    log = AuditLog(path)
    journal.add(log, "did", "expect", 5)
    entry = json.loads(path.read_text())
    class Fixed:        # 01:00 in India on the 5th is still the 4th in UTC
        def verify(self): return True, None
        def read(self): return [{**entry, "ts": "2026-03-04T19:30:00+00:00"}]
    assert journal.entries(Fixed())[0]["written"] == "2026-03-05"
