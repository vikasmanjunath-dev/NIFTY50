"""Debug pass: a backup cut short by a full disk never takes a dated name, and "remove my data" also reaches set-aside copies."""
import importlib.util
import shutil
from pathlib import Path

import pytest

from nifty_analyser.ops import wipe
from nifty_analyser.ops.audit import AuditLog


def load_script():
    spec = importlib.util.spec_from_file_location("backup_ledgers", Path(__file__).resolve().parents[1] / "scripts" / "backup_ledgers.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _source(tmp_path):
    source = tmp_path / "src"
    for name in ("journal_ledger.jsonl", "vol_ledger.jsonl"):
        AuditLog(source / name).append("k", {"a": 1})
    return source


def test_a_full_disk_leaves_no_half_backup(monkeypatch, tmp_path):
    module, source, target = load_script(), _source(tmp_path), tmp_path / "backups"
    module.backup(source, target, "1", project=tmp_path / "proj")
    real = shutil.copy2

    def full_disk(src, dst):
        if src.name == "vol_ledger.jsonl":
            raise OSError(28, "No space left on device")
        return real(src, dst)

    monkeypatch.setattr(module.shutil, "copy2", full_disk)
    with pytest.raises(OSError):
        module.backup(source, target, "2", project=tmp_path / "proj")
    assert [p.name for p in target.iterdir()] == ["nifty-ledgers-1"]
    good = (target / "nifty-ledgers-1" / "vol_ledger.jsonl").read_bytes()
    with pytest.raises(OSError):
        module.add_to_latest(source / "vol_ledger.jsonl", target, project=tmp_path / "proj")
    assert (target / "nifty-ledgers-1" / "vol_ledger.jsonl").read_bytes() == good


def test_wipe_removes_the_journal_from_set_aside_copies(tmp_path):
    processed, backups = tmp_path / "processed", tmp_path / "backups"
    for folder in (processed, backups / "suspect-ledgers-1"):
        AuditLog(folder / "journal_ledger.jsonl").append("k", {})
    (processed / "backup_dir.txt").write_text(str(backups))
    assert wipe.wipe(processed)["removed"] == 2 and not list(tmp_path.rglob("journal_ledger.jsonl"))
