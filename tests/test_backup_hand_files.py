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
    dated = tmp_path / "out" / "nifty-ledgers-1"
    assert (dated / "thresholds.json").read_text() == "[1]" and not (dated / "holidays.txt").exists()
    (folder / "holidays.txt").write_text("2026-01-26\n")
    copy = encrypted_copy(folder, tmp_path / "enc", "correct horse battery", "1", project=tmp_path / "project")
    assert restore(copy, tmp_path / "back", "correct horse battery") == ["holidays.txt", "thresholds.json", "vol_ledger.jsonl"]


def test_download_zip_holds_them(tmp_path):
    pages = SimpleNamespace(processed=source(tmp_path), ctx=SimpleNamespace(now_fn=lambda: datetime(2026, 1, 2)))
    names = zipfile.ZipFile(io.BytesIO(RecordPages.backup(pages).body)).namelist()
    assert names == ["vol_ledger.jsonl", "thresholds.json", "chain_status.json"]
