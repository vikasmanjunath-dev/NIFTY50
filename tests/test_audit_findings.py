"""Findings from reading the code added after 1fbb103 (T-339)."""
import importlib.util
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import pytest

from nifty_analyser.ops import decision_journal as journal, snapshot_inputs, usage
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


def test_a_snapshot_with_an_empty_table_can_be_replayed(tmp_path):
    empty = pd.DataFrame({"event_time": pd.to_datetime([]), "close": pd.Series([], dtype=float)})
    snapshot_inputs.save(tmp_path, "2026-01-02", {"announcements": empty}, {})
    back = snapshot_inputs.load(tmp_path, "2026-01-02")[0]["announcements"]
    assert len(back) == 0 and list(back.columns) == ["event_time", "close"]


def test_openings_counted_together_are_all_kept(tmp_path):
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda _: usage.count(tmp_path / "usage.json", "2026-01-02"), range(200)))
    assert usage.read(tmp_path / "usage.json") == {"2026-01-02": 200}


def test_the_hosted_copy_has_no_address_for_local_only_pages():
    import sys

    from nifty_analyser.ops.web import WEB_DIR
    sys.path.insert(0, str(WEB_DIR.parents[1] / "scripts"))
    from export_static import page_redirects

    sources = " ".join(r["source"] for r in page_redirects())
    assert "system" in sources and not any(p in sources for p in ("markets", "m500", "review", "calendar"))



def test_a_failed_text_write_keeps_the_previous_file(tmp_path, monkeypatch):
    from pathlib import Path

    from nifty_analyser.data.timestamps import write_text_atomic

    target = tmp_path / "corporate_actions.json"
    write_text_atomic(target, "[1]")

    def full_disk(self, text):
        with open(self, "w") as handle:
            handle.write(text[:2])
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_text", full_disk)
    with pytest.raises(OSError):
        write_text_atomic(target, "[1, 2, 3]")
    assert target.read_text() == "[1]" and list(tmp_path.iterdir()) == [target]
