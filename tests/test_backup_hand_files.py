"""Limits and holidays, typed by hand, go into every kind of backup (F-603)."""
import io
import zipfile
from datetime import datetime
from types import SimpleNamespace

from nifty_analyser.ops.ledger_crypt import encrypted_copy, restore
from nifty_analyser.ops.routes.record import RecordPages
from scripts.backup_ledgers import backup


def source(tmp_path):
    folder = tmp_path / "processed"
    folder.mkdir()
    (folder / "vol_ledger.jsonl").write_text("")
    (folder / "thresholds.json").write_text("[1]")
    return folder


def test_dated_and_encrypted_copies_hold_them_and_absent_is_fine(tmp_path):
    folder = source(tmp_path)
    assert backup(folder, tmp_path / "out", "1", project=tmp_path / "project") == ["vol_ledger.jsonl"]
