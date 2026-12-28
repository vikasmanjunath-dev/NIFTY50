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
